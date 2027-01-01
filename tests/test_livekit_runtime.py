import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from livekit.agents import AgentSession, inference, llm
from livekit.agents.llm import ChatContext

REPO = Path(__file__).resolve().parents[1]
WIZARD = REPO / "automation/agent_wizard.py"
BUILDER = REPO / "tools/builder.py"
sys.path.insert(0, str(WIZARD.parent))
from agent_wizard import build


@contextmanager
def loaded_worker(target):
    # Python legt beim Skriptstart den Build ganz vorn im Modulpfad ab. Jeder echte
    # Worker läuft in seinem eigenen Prozess und lädt auch optionale Module neu.
    def runtime_modules():
        return [key for key in sys.modules if key == "voice_runtime" or key.startswith("voice_runtime.")]

    previous = {key: sys.modules.pop(key) for key in runtime_modules()}
    try:
        with patch.object(sys, "path", [str(target), *sys.path]), patch.object(sys, "dont_write_bytecode", True):
            yield runpy.run_path(str(target / "agent.py"))
    finally:
        for key in runtime_modules():
            del sys.modules[key]
        sys.modules.update(previous)


class LiveKitRuntime(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {
            "LIVEKIT_URL": "wss://example.invalid", "LIVEKIT_API_KEY": "test",
            "LIVEKIT_API_SECRET": "offline-test-secret-for-runtime-probe",
            "LIVEKIT_AGENT_NAME_OVERRIDE": "", "DS_WIZARD_LOG_DIR": str(self.root / "log"),
        }))
        self.profile = dict(id="probe", name="Lina", address="du", persona="Beraterin",
                            style="freundlich", product="Testprodukt", goal="Beratung",
                            knowledge="Beispielwissen", stt="deepgram/nova-3",
                            llm="openai/gpt-4o-mini", tts="cartesia/sonic-3:test")

    async def start_registered(self, worker, metadata=""):
        server = worker["server"]
        self.assertEqual(server._agent_name, worker["profile"]["id"])
        self.assertIs(server._entrypoint_fnc, worker["entrypoint"])
        ctx = SimpleNamespace(room=SimpleNamespace(metadata="untrusted"), job=SimpleNamespace(metadata=metadata),
                              connect=AsyncMock())
        # Modelladapter, AgentServer, AgentSession und Toolregistrierung sind real.
        # Unterbunden werden Netzwerkvorwärmung, Raumstart und Sprachausgabe.
        with patch.object(inference.LLM, "prewarm"), patch.object(AgentSession, "start", autospec=True) as start, \
             patch.object(AgentSession, "generate_reply", autospec=True) as greeting:
            await server._entrypoint_fnc(ctx)
        start.assert_awaited_once()
        ctx.connect.assert_awaited_once()
        greeting.assert_called_once()
        session = start.await_args.args[0]
        self.assertIsInstance(session, AgentSession)
        self.assertIs(start.await_args.kwargs["room"], ctx.room)
        self.addAsyncCleanup(session.llm.aclose)
        return session, start.await_args.kwargs["agent"], greeting.call_args.kwargs["instructions"]

    async def test_generated_worker_and_startup(self):
        target = build(self.root, self.profile)
        # Startet die Worker-CLI nur bis zur lokalen Befehlsübersicht.
        subprocess.run([sys.executable, target / "agent.py", "--help"], check=True, capture_output=True)
        self.assertEqual(build(self.root, self.profile), target)
        with loaded_worker(target) as worker:
            session, agent, greeting = await self.start_registered(worker)
            self.assertIn("Beispielwissen", agent.instructions)
            self.assertIn("Deutsch", greeting)
            self.assertIsNone(session.userdata.hormones)
            self.assertEqual(agent.tools, [])
            self.assertFalse((target / "voice_runtime/callback.py").exists())

    async def test_worker_cli_and_registered_call_read_utf8_bom(self):
        target = build(self.root, dict(self.profile, name="Léna"))
        path = target / "profile.json"
        path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8-sig")
        cli = subprocess.run([sys.executable, target / "agent.py", "--help"], capture_output=True, text=True)
        self.assertEqual(cli.returncode, 0, cli.stderr)
        with loaded_worker(target) as worker:
            _, agent, _ = await self.start_registered(worker)
            self.assertIn("Léna", agent.instructions)

    async def test_conversation_roles_and_build_contents(self):
        custom = files("voice_hormones.profiles").joinpath("support_de.toml").read_text()
        for role, situation in [("verkauf", "kaufsignal"), ("support", "problem_klar"),
                                ("recruiting", None), ("individuell", "problem_klar"), ("aus", None)]:
            with self.subTest(role=role):
                data = dict(self.profile, gespraechsrolle=role)
                if role == "individuell":
                    data["hormonprofil_toml"] = custom
                target = build(self.root, data)
                self.assertEqual(bool(list(target.glob("*.whl"))), role != "aus")
                with loaded_worker(target) as worker:
                    agent = worker["make_agent"](data)
                    self.assertEqual(len(agent.tools), int(role != "aus"))
                    self.assertIn("Beispielwissen", agent.instructions)
                    if situation:
                        tool = agent.tools[0]
                        self.assertEqual(tool.id, "update_hormones")
                        self.assertTrue(await tool(None, situation, "hoch", "synthetischer Test"))
                        self.assertIn(situation, agent.instructions)

    async def test_calls_have_separate_states_and_english_profile_reaches_audio(self):
        with loaded_worker(build(self.root, dict(self.profile, gespraechsrolle="support"))) as worker:
            first, first_agent, _ = await self.start_registered(worker)
            await first_agent.tools[0](None, "problem_klar", "hoch")
            second, second_agent, _ = await self.start_registered(worker)
            self.assertIsNot(first.userdata, second.userdata)
            self.assertIsNot(first_agent.tools[0], second_agent.tools[0])
            self.assertNotEqual(first.userdata.hormones.controller.state.levels,
                                second.userdata.hormones.controller.state.levels)
        data = dict(self.profile, language="en", persona="Front desk", address="you", stt="deepgram/nova-3:en-US",
                    llm="openai/gpt-4o", tts="cartesia/sonic-3:other")
        with loaded_worker(build(self.root, data)) as worker:
            session, agent, greeting = await self.start_registered(worker)
            self.assertIn("Front desk", agent.instructions)
            self.assertIn("Speak English", agent.instructions)
            self.assertIn("English", greeting)
            self.assertEqual(session.stt.model, "deepgram/nova-3")
            self.assertEqual(session.stt._opts.language, "en-US")
            self.assertEqual(session.llm.model, "openai/gpt-4o")
            self.assertEqual(session.tts.model, "cartesia/sonic-3")
            self.assertEqual(session.tts._opts.voice, "other")
            self.assertEqual(session.tts._opts.language, "en")

    async def test_builder_profile_reaches_registered_agent_and_callback(self):
        doc = self.root / "haus.md"
        doc.write_text("Am Teststandort beginnt der Frühstücksservice um acht.", encoding="utf-8")
        text_profile = Path(subprocess.check_output([
            sys.executable, BUILDER, "build", "--name", "Mira", "--role", "hotel", "--goal", "Gäste beraten",
            "--tool", "wissen-nachschlagen", "--tool", "n8n-callback", "--source", doc, "--out", self.root / "text",
        ], text=True).strip())
        question = "Wann beginnt der Frühstücksservice?"
        text_answer = json.loads(subprocess.check_output(
            [sys.executable, text_profile / "lookup_knowledge.py", question], text=True))
        base = [sys.executable, WIZARD, "--root", str(self.root / "voice"), "--id", "hotel-test"]
        subprocess.run([*base, "new", "--from-profile", text_profile, "--style", "ruhig", "--address", "Sie",
                        "--product", "Fiktives Hotel", "--tenant-id", "hotel", "--stt", self.profile["stt"],
                        "--llm", self.profile["llm"], "--tts", self.profile["tts"], "--greeting", "Begrüße den Gast."],
                       check=True, capture_output=True)
        subprocess.run([*base, "check"], check=True, capture_output=True)
        subprocess.run([*base, "build"], check=True, capture_output=True)
        target, = (self.root / "voice/builds/hotel-test").iterdir()
        metadata = json.dumps({"callback": {"tenant_id": "hotel", "lead_id": "testgast", "call_id": "testanruf"}})
        with loaded_worker(target) as worker, patch.dict(os.environ, {
            "N8N_CALLBACK_URL": "https://example.invalid/test", "N8N_CALLBACK_TOKEN": "test",
        }):
            _, agent, greeting = await self.start_registered(worker, metadata)
            self.assertEqual(greeting, "Begrüße den Gast.")
            method = json.loads((text_profile / "profile.json").read_text())["method"]
            for text in ("Mira", "Fachrolle: hotel", method, "haus.md", doc.read_text(), "Sie"):
                self.assertIn(text, agent.instructions)
            tools = {tool.id: tool for tool in agent.tools}
            self.assertEqual(set(tools), {"lookup_knowledge", "request_callback"})
            found = await llm.execute_function_call(
                llm.FunctionToolCall(name="lookup_knowledge", arguments=json.dumps({"query": question}), call_id="test"),
                llm.ToolContext(agent.tools))
            self.assertIsNone(found.raw_exception)
            self.assertEqual(found.raw_output, text_answer)
            self.assertEqual(text_answer, {"status": "gefunden", "treffer": [{"quelle": "haus.md", "text": doc.read_text()}]})
            history = ChatContext()
            history.add_message(role="user", content="Ja, ich möchte einen Rückruf.")
            context = SimpleNamespace(speech_handle=SimpleNamespace(interrupted=False),
                                      session=SimpleNamespace(user_state="listening", history=history))
            with patch("voice_runtime.callback._exchange", new_callable=AsyncMock,
                       side_effect=["absent", "recorded"]) as exchange:
                result = await tools["request_callback"](context)
            self.assertEqual(result["status"], "recorded")
            self.assertEqual([call.args[-1] for call in exchange.await_args_list], ["status", "request"])
            assignment = exchange.await_args.args[2]
            self.assertEqual((assignment.tenant_id, assignment.lead_id, assignment.call_id),
                             ("hotel", "testgast", "testanruf"))

    async def test_damaged_optional_role_preserves_call_and_registered_tools(self):
        data = dict(self.profile, tools_requested=["wissen-nachschlagen", "n8n-callback"], tenant_id="hotel")
        metadata = json.dumps({"callback": {"tenant_id": "hotel", "lead_id": "gast", "call_id": "anruf"}})
        with loaded_worker(build(self.root, data)) as worker:
            for damaged in (
                {"gespraechsrolle": "unbekannt"}, {"gespraechsrolle": None}, {"gespraechsrolle": []},
                {"gespraechsrolle": "individuell"}, {"gespraechsrolle": "individuell", "hormonprofil_toml": "["},
                {"gespraechsrolle": "individuell", "hormonprofil_toml": "[meta]"},
                {"gespraechsrolle": "individuell", "hormonprofil_toml": 'meta = "falsch"\nhormones = {}\ntexts = {}'},
            ):
                with self.subTest(damaged=damaged):
                    with self.assertRaises(ValueError):
                        build(self.root, dict(data, **damaged))
                    with patch.dict(worker["profile"], damaged), self.assertLogs("voice_runtime.state", "WARNING"):
                        session, agent, _ = await self.start_registered(worker, metadata)
                    self.assertIsNone(session.userdata.hormones)
                    self.assertIn("Beispielwissen", agent.instructions)
                    self.assertEqual({tool.id for tool in agent.tools}, {"lookup_knowledge", "request_callback"})
            with (patch.dict(worker["profile"], gespraechsrolle="support"), patch.dict(sys.modules, voice_hormones=None),
                  self.assertLogs("voice_runtime.state", "WARNING")):
                session, agent, _ = await self.start_registered(worker, metadata)
            self.assertIsNone(session.userdata.hormones)
            self.assertEqual({tool.id for tool in agent.tools}, {"lookup_knowledge", "request_callback"})

    async def test_optional_kit_errors_preserve_registered_call_and_business_tools(self):
        data = dict(self.profile, gespraechsrolle="support", role="hotel", method="Gastwunsch klären",
                    tools_requested=["wissen-nachschlagen", "n8n-callback"], tenant_id="hotel")
        metadata = json.dumps({"callback": {"tenant_id": "hotel", "lead_id": "gast", "call_id": "anruf"}})
        history = ChatContext()
        history.add_message(role="user", content="Wie ist der Stand meines Rückrufs?")
        context = SimpleNamespace(speech_handle=SimpleNamespace(interrupted=False),
                                  session=SimpleNamespace(user_state="listening", history=history))
        with (loaded_worker(build(self.root, data)) as worker,
              patch.dict(os.environ, N8N_CALLBACK_URL="https://example.invalid/test", N8N_CALLBACK_TOKEN="test")):
            calls = []
            for method in ("install", "HormoneKit.voice_instructions", "HormoneKit.bind"):
                with self.subTest(method=method):
                    with (patch(f"voice_hormones.{method}", side_effect=RuntimeError("Testfehler")) as failed,
                          self.assertLogs("voice_runtime", "WARNING")):
                        session, agent, _ = await self.start_registered(worker, metadata)
                    failed.assert_called_once()
                    self.assertIsNone(session.userdata.hormones)
                    self.assertEqual(agent.instructions, worker["instructions"](data))
                    tools = {tool.id: tool for tool in agent.tools}
                    self.assertEqual(set(tools), {"lookup_knowledge", "request_callback"})
                    self.assertEqual((await tools["lookup_knowledge"]("Beispielwissen"))["status"], "gefunden")
                    with patch("voice_runtime.callback._exchange", new_callable=AsyncMock, return_value="absent") as exchange:
                        self.assertEqual((await tools["request_callback"](context))["status"], "not_recorded")
                    exchange.assert_awaited_once()
                    assignment, operation = exchange.await_args.args[-2:]
                    self.assertEqual((assignment.tenant_id, assignment.lead_id, assignment.call_id, operation),
                                     ("hotel", "gast", "anruf", "status"))
                    if method == "HormoneKit.bind":
                        self.assertIsNot(agent, failed.call_args.args[0])
                    calls.append(session)
            healthy, agent, _ = await self.start_registered(worker, metadata)
            self.assertEqual(len({id(call.userdata) for call in [*calls, healthy]}), 4)
            self.assertIsNotNone(healthy.userdata.hormones)
            self.assertIn("update_hormones", {tool.id for tool in agent.tools})
            with self.assertRaisesRegex(ValueError, "Pflichtmodul fehlt: knowledge"):
                worker["make_agent"](dict(data, knowledge=" "))
            with self.assertRaisesRegex(ValueError, "tenant-id"):
                worker["make_agent"](dict(data, tenant_id=""))

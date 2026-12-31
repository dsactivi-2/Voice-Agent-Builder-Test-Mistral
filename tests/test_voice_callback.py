"""Offline-Vertragstest vom LiveKit-Toolaufruf bis zur dauerhaft gespeicherten Warteschlange."""

import asyncio
import json
import os
import re
import secrets
import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from livekit.agents import Agent, AgentSession, RunContext, llm
from livekit.agents.llm.utils import function_arguments_to_pydantic_model
from livekit.agents.voice.speech_handle import SpeechHandle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "automation/voice_template"))
from voice_runtime import callback


INTEGRATIONS = ROOT / "integrations"
WORKFLOW = json.loads((INTEGRATIONS / "n8n-rueckruf.json").read_text(encoding="utf-8"))
NODES = {node["name"]: node for node in WORKFLOW["nodes"]}
EXAMPLE = {"tenant_id": "praxis-a", "call_id": "call-3", "lead_id": "lead-17"}
CONFIRM = "Ja, ich möchte einen Rückruf."


class OfflineQueue:
    """Führt beide mitgelieferten n8n-Abfragen mit unabhängigen lokalen DB-Verbindungen aus."""

    def __init__(self, directory):
        self.path = str(Path(directory) / "queue.db")
        ddl = (INTEGRATIONS / "n8n-rueckruf.sql").read_text(encoding="utf-8")
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            self.functions(db, "fixture")
            for create_table in re.findall(r"^CREATE TABLE .*?;", ddl, re.MULTILINE | re.DOTALL):
                db.execute(create_table)
            db.executemany("INSERT INTO call_leads VALUES (?, ?, ?)", [
                ("praxis-a", "call-3", "lead-17"), ("praxis-b", "call-3", "lead-99"),
            ])

    @staticmethod
    def functions(db, role):
        db.create_function("regexp_like", 2, lambda value, pattern: bool(re.search(pattern, value)))
        db.create_function("current_setting", 1, {"session_authorization": role}.__getitem__)
        db.execute("PRAGMA foreign_keys = ON")

    def dispatch(self, body, request_id, role="praxis-a"):
        params = {str(index): value for index, value in enumerate((
            body["operation"], body["tenant_id"], body["call_id"], body["lead_id"], request_id,
        ), 1)}
        with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
            self.functions(db, role)
            db.row_factory = sqlite3.Row
            db.execute("ATTACH DATABASE ? AS voice_callback", (self.path,))
            db.execute(NODES["Rückruf eintragen"]["parameters"]["query"], params).fetchall()
            return dict(db.execute(NODES["Auftragsstand lesen"]["parameters"]["query"], params).fetchone())

    def requests(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT tenant_id, call_id, lead_id, request_id FROM requests").fetchall()


class CallbackContract(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.queue = OfflineQueue(tmp.name)
        self.http_calls = []
        self.token = secrets.token_urlsafe(32)
        self.url = "https://callback.invalid/webhook/voice-callback"
        self.enterContext(patch.dict(os.environ, N8N_CALLBACK_URL=self.url, N8N_CALLBACK_TOKEN=self.token))
        self.tool = self.make_tool()
        self.context = RunContext(
            session=AgentSession(), speech_handle=SpeechHandle.create(),
            function_call=llm.FunctionCall(name="request_callback", arguments="{}", call_id="tool-call"),
        )
        self.reply = self.queue_reply
        client = MagicMock()
        client.post = self.post
        self.http = self.enterContext(patch.object(callback.aiohttp, "ClientSession"))
        self.http.return_value.__aenter__.return_value = client

    @staticmethod
    def make_tool(binding=EXAMPLE):
        return callback.build_callback_tool("praxis-a", json.dumps({"callback": binding}))

    def say(self, text, role="user"):
        return self.context.session.history.add_message(role=role, content=text)

    async def invoke(self, tool=None, **arguments):
        agent = Agent(instructions="Offline-Probe", tools=[tool or self.tool])
        outcome = await llm.execute_function_call(
            llm.FunctionToolCall(name="request_callback", arguments=json.dumps(arguments), call_id=str(uuid4())),
            llm.ToolContext(agent.tools), call_ctx=self.context,
        )
        self.assertIsNone(outcome.raw_exception)
        return outcome.raw_output

    def queue_reply(self, body, request_id):
        return 200, "application/json", json.dumps(self.queue.dispatch(body, request_id)).encode()

    @asynccontextmanager
    async def post(self, url, *, json, headers, allow_redirects):
        self.assertEqual(url, self.url)
        self.assertFalse(allow_redirects)
        self.assertEqual(headers["Authorization"], f"Bearer {self.token}")
        self.assertEqual(set(json), {"operation", "tenant_id", "lead_id", "call_id"})
        self.assertEqual(set(headers), {"Authorization", "Idempotency-Key"})
        request_id = headers["Idempotency-Key"]
        self.http_calls.append((json["operation"], request_id))
        status, content_type, body = self.reply(json, request_id)

        async def iter_chunked(size):
            for pos in range(0, len(body), min(size, 127)):
                yield body[pos:pos + min(size, 127)]

        yield SimpleNamespace(status=status, content_type=content_type,
                              content=SimpleNamespace(iter_chunked=iter_chunked))

    async def test_real_sdk_dispatch_and_durable_scoped_receipt(self):
        params = function_arguments_to_pydantic_model(self.tool).model_json_schema()
        self.assertEqual(params["properties"], {})
        self.say(CONFIRM)
        # Das SDK kann zusätzliche Modellargumente verwerfen. Die Identität kommt immer aus dem Dispatch.
        saved = await self.invoke(tenant_id="praxis-b", lead_id="lead-99", callback_url="https://other.invalid")
        self.assertEqual(saved["status"], "recorded")
        self.assertEqual(self.queue.requests(), [("praxis-a", "call-3", "lead-17", saved["request_id"])])
        self.assertEqual(self.http_calls, [("status", saved["request_id"]), ("request", saved["request_id"])])
        self.assertEqual((await self.invoke()), saved)
        self.assertEqual(self.http_calls[-1], ("status", saved["request_id"]))
        self.assertEqual(len(self.queue.requests()), 1)
        self.assertEqual(self.http.call_args.kwargs["timeout"].total, 3)
        self.assertTrue(self.http.call_args.kwargs["trust_env"])

    async def test_scheduled_livekit_turn_executes_tool_after_caller_transcript(self):
        class OfflineModel(llm.LLM):
            def chat(self, **kwargs):
                raise AssertionError("Der Test verwendet ausschließlich den lokalen llm_node.")

        class ScriptedAgent(Agent):
            async def llm_node(self, chat_ctx, tools, model_settings):
                if isinstance(chat_ctx.items[-1], llm.FunctionCallOutput):
                    yield "Ergebnis geprüft."
                else:
                    tool_call = llm.FunctionToolCall(name="request_callback", arguments="{}", call_id="offline")
                    yield llm.ChatChunk(id="turn", delta=llm.ChoiceDelta(tool_calls=[tool_call]))

        session = AgentSession(llm=OfflineModel())
        async with session:
            await session.start(agent=ScriptedAgent(instructions="Offline-Probe", tools=[self.tool]), record=False)
            async with asyncio.timeout(5):
                await session.run(user_input=CONFIRM, input_modality="audio")
        self.assertEqual([op for op, _ in self.http_calls], ["status", "request"])
        self.assertEqual(len(self.queue.requests()), 1)

    async def test_model_cannot_confirm_or_reuse_a_revoked_user_turn(self):
        self.say(CONFIRM, role="assistant")
        for text in ("", "Ja", "Ja, ich möchte einen Rückruf?", "Bitte keinen Rückruf.",
                     "Wenn ich Ja, ich möchte einen Rückruf sage, was passiert dann?"):
            with self.subTest(text=text):
                self.say(text)
                self.assertEqual((await self.invoke(confirmed=True))["status"], "confirmation_required")
        self.say(CONFIRM)
        self.say("Ich habe es mir anders überlegt.")
        self.assertEqual((await self.invoke())["status"], "confirmation_required")
        self.say(CONFIRM)
        self.context.speech_handle.interrupt()
        self.assertEqual((await self.invoke())["status"], "confirmation_required")
        self.assertEqual(self.queue.requests(), [])
        self.http.assert_not_called()

    async def test_revocation_during_status_check(self):
        self.say(CONFIRM)

        def revoke(body, request_id):
            self.say("Stopp.")
            return self.queue_reply(body, request_id)

        self.reply = revoke
        self.assertEqual((await self.invoke())["status"], "confirmation_required")
        self.assertEqual([op for op, _ in self.http_calls], ["status"])
        self.assertEqual(self.queue.requests(), [])

    async def test_caller_status_question_only_reads_even_if_request_is_absent(self):
        for text in ("Wie ist der Stand meines Rückrufs?", "What is the status of my callback?"):
            self.say(text)
            self.assertEqual((await self.invoke())["status"], "not_recorded")
        self.assertEqual(self.queue.requests(), [])
        self.assertEqual([op for op, _ in self.http_calls], ["status", "status"])

    async def test_english_confirmation_and_normalized_punctuation(self):
        self.say("Yes, I would like a callback!")
        self.assertEqual((await self.invoke())["status"], "recorded")
        self.say("ja   ich möchte einen rückruf")
        self.assertEqual((await self.invoke())["status"], "recorded")
        self.assertEqual(len(self.queue.requests()), 1)

    async def test_missing_or_ambiguous_trusted_assignment_stops_before_network(self):
        self.say(CONFIRM)
        for metadata in (None, "", "[]", '"""', '{}', '{"callback":{}}',
                         '{"callback":{}, "callback":' + json.dumps(EXAMPLE) + '}',
                         json.dumps({"callback": dict(EXAMPLE, tenant_id="praxis-b")}),
                         json.dumps({"callback": dict(EXAMPLE, lead_id=["lead-17", "lead-99"])}),
                         json.dumps({"callback": dict(EXAMPLE, call_id="")}),
                         json.dumps({"callback": dict(EXAMPLE, lead_id="test@example.invalid")})):
            with self.subTest(metadata=metadata):
                tool = callback.build_callback_tool("praxis-a", metadata)
                self.assertEqual((await self.invoke(tool))["status"], "unavailable")
        self.http.assert_not_called()

    async def test_receiver_rejects_unassigned_lead_and_foreign_database_role(self):
        self.say(CONFIRM)
        tool = self.make_tool(dict(EXAMPLE, lead_id="lead-99"))
        self.assertEqual((await self.invoke(tool))["status"], "unavailable")
        status, key = self.http_calls[0]
        self.assertEqual(status, "status")
        foreign = dict(EXAMPLE, tenant_id="praxis-b", lead_id="lead-99", operation="request")
        self.assertEqual(self.queue.dispatch(foreign, key, role="praxis-a")["status"], "rejected")
        self.assertEqual(self.queue.requests(), [])

    async def test_lost_reply_after_commit_restarts_with_status_of_same_request(self):
        self.say(CONFIRM)

        def lose_write_reply(body, request_id):
            result = self.queue_reply(body, request_id)
            if body["operation"] == "request":
                raise TimeoutError("synthetisch " + self.token)
            return result

        self.reply = lose_write_reply
        unclear = await self.invoke()
        self.assertEqual(unclear["status"], "unknown")
        self.assertNotIn(self.token, str(unclear))
        self.assertNotIn("lead-17", str(unclear))
        self.assertEqual(len(self.queue.requests()), 1)
        self.reply = self.queue_reply
        self.say("Wie ist der Stand meines Rückrufs?")
        resumed = await self.invoke(self.make_tool())
        self.assertEqual(resumed["status"], "recorded")
        self.assertEqual(unclear["request_id"], resumed["request_id"])
        self.assertEqual(self.http_calls, [(op, resumed["request_id"]) for op in ("status", "request", "status")])
        self.assertEqual(len(self.queue.requests()), 1)

    async def test_timeout_before_storage_allows_retry_with_same_id(self):
        self.say(CONFIRM)

        def unavailable(body, request_id):
            if body["operation"] == "request":
                raise TimeoutError
            return self.queue_reply(body, request_id)

        self.reply = unavailable
        failed = await self.invoke()
        self.assertEqual(failed["status"], "unknown")
        self.assertEqual(self.queue.requests(), [])
        self.reply = self.queue_reply
        done = await self.invoke(self.make_tool())
        self.assertEqual(done["status"], "recorded")
        self.assertEqual(done["request_id"], failed["request_id"])
        self.assertEqual(len(self.queue.requests()), 1)

    async def test_only_correlated_durable_receipt_counts_as_success(self):
        self.say(CONFIRM)
        for code, content_type, data, expected in (
            (204, "", b"", "unknown"), (200, "text/html", b"OK", "unknown"),
            (200, "application/json", b'{"status":"recorded","request_id":"other"}', "unknown"),
            (200, "application/json", b"[" * 2200, "unknown"),
            (302, "text/html", b"redirect", "unknown"), (403, "text/plain", b"Forbidden", "unavailable"),
            (500, "text/plain", b"internal", "unknown"),
        ):
            with self.subTest(code=code, content_type=content_type, expected=expected):
                self.reply = lambda *_: (code, content_type, data)
                self.assertEqual((await self.invoke())["status"], expected)
        self.reply = lambda body, key: (200, "application/json", json.dumps({
            "status": "accepted", "request_id": key,
        }).encode())
        self.assertEqual((await self.invoke())["status"], "unknown")
        self.assertEqual(self.queue.requests(), [])
        self.assertTrue(all(op == "status" for op, _ in self.http_calls))

    async def test_disabled_or_unsafe_configuration_blocks_http(self):
        self.say(CONFIRM)
        for url, token in [
            ("", self.token), (self.url, ""), ("http://callback.invalid/a", self.token),
            ("https://user@callback.invalid/a", self.token), ("https://callback.invalid/a#frag", self.token),
            ("https://callback.invalid/a?key=sample", self.token), ("https://callback.invalid:x/a", self.token),
            (self.url, "bad\nvalue"),
        ]:
            with self.subTest(url=url):
                with patch.dict(os.environ, N8N_CALLBACK_URL=url, N8N_CALLBACK_TOKEN=token):
                    self.assertEqual((await self.invoke(self.make_tool()))["status"], "unavailable")
        self.http.assert_not_called()

    async def test_actual_workflow_sql_deduplicates_concurrent_submissions(self):
        self.say(CONFIRM)
        # Zwei unabhängige Zusteller sehen vorab denselben freien Auftrag.
        key = callback.Assignment(**EXAMPLE).request_id
        self.assertEqual(self.queue.dispatch(dict(EXAMPLE, operation="status"), key)["status"], "absent")
        with ThreadPoolExecutor(max_workers=6) as pool:
            loop = asyncio.get_running_loop()
            receipts = await asyncio.gather(*(
                loop.run_in_executor(pool, self.queue.dispatch, dict(EXAMPLE, operation="request"), key)
                for _ in range(8)
            ))
        self.assertEqual(receipts, [{"status": "recorded", "request_id": key}] * 8)
        self.assertEqual(self.queue.requests(), [("praxis-a", "call-3", "lead-17", key)])
        other_key = callback.Assignment("praxis-a", "lead-17", "a-new-call").request_id
        self.assertEqual(self.queue.dispatch(dict(EXAMPLE, operation="request"), other_key)["status"], "rejected")
        self.assertEqual(len(self.queue.requests()), 1)

    def test_receiver_accepts_one_uuid4_for_status_write_and_retry(self):
        key = str(uuid4())
        for operation, expected in (("status", "absent"), ("request", "recorded"),
                                    ("request", "recorded"), ("status", "recorded")):
            receipt = self.queue.dispatch(dict(EXAMPLE, operation=operation), key)
            self.assertEqual(receipt, {"status": expected, "request_id": key})
        self.assertEqual(self.queue.requests(), [("praxis-a", "call-3", "lead-17", key)])

    def test_schema_and_upgrade_force_row_security_on_both_tables(self):
        for name, schema in (("n8n-rueckruf.sql", ""), ("n8n-rueckruf-upgrade.sql", "voice_callback.")):
            ddl = (INTEGRATIONS / name).read_text(encoding="utf-8")
            for table in ("call_leads", "requests"):
                with self.subTest(script=name, table=table):
                    self.assertIn(f"ALTER TABLE {schema}{table} FORCE ROW LEVEL SECURITY;", ddl)

    def test_n8n_workflow_is_inactive_and_explicitly_authenticated(self):
        self.assertFalse(WORKFLOW["active"])
        webhook = NODES["Eingang"]["parameters"]
        self.assertEqual((webhook["authentication"], webhook["httpMethod"], webhook["responseMode"]),
                         ("headerAuth", "POST", "responseNode"))
        self.assertEqual(WORKFLOW["settings"]["saveDataErrorExecution"], "none")
        self.assertTrue(NODES["Rückruf eintragen"]["alwaysOutputData"])
        for source, target in zip(WORKFLOW["nodes"], WORKFLOW["nodes"][1:]):
            edge = WORKFLOW["connections"][source["name"]]["main"][0][0]
            self.assertEqual(edge["node"], target["name"])
        for name in ("Rückruf eintragen", "Auftragsstand lesen"):
            params = NODES[name]["parameters"]
            self.assertIn("$5", params["query"])
            self.assertIn("idempotency-key", params["options"]["queryReplacement"])
            self.assertNotIn("{{", params["query"])

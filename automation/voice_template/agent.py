"""Einstieg für python agent.py start und die LiveKit-Worker-CLI."""

import json
import sys
from pathlib import Path

# Die geprüfte Build-Fassung bleibt auch beim lokalen Start frei von Bytecode-Dateien.
sys.dont_write_bytecode = True

from livekit.agents import AgentServer, JobContext, cli

from voice_runtime.factory import make_agent as make_agent
from voice_runtime.lifecycle import start_call
from voice_runtime.models import create_session
from voice_runtime.prompts import instructions as instructions
from voice_runtime.state import new_state

profile = json.loads(Path(__file__).with_name("profile.json").read_text(encoding="utf-8-sig"))
server = AgentServer()


def session():
    return create_session(profile, new_state(profile))


@server.rtc_session(agent_name=profile["id"])
async def entrypoint(ctx: JobContext):
    await start_call(ctx, profile)


if __name__ == "__main__":
    cli.run_app(server)

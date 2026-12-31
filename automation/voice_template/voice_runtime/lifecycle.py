"""Sitzung starten, mit dem Raum verbinden und die gewählte Begrüßung sprechen."""

from .factory import make_agent
from .language import greeting
from .models import create_session
from .state import new_state
from .tools import CALLBACK


async def start_call(ctx, profile):
    state = new_state(profile)
    voice = create_session(profile, state)
    metadata = ctx.job.metadata if CALLBACK in profile.get("tools_requested", []) else None
    agent = make_agent(profile, state, dispatch_metadata=metadata)
    await voice.start(room=ctx.room, agent=agent)
    await ctx.connect()
    voice.generate_reply(instructions=greeting(profile))

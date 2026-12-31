"""Den LiveKit-Agenten für genau einen Anruf aus den ausgewählten Modulen bauen."""

from livekit.agents import Agent

from .prompts import instructions
from .state import new_state
from .tools import runtime_tools


def make_agent(profile, state=None, *, dispatch_metadata=None):
    if state is None:
        state = new_state(profile)
    prompt = instructions(profile)
    tools = runtime_tools(profile, dispatch_metadata)
    kit = state.hormones
    if kit is not None:
        prompt = kit.voice_instructions(prompt)
        tools = [*kit.tools, *tools]
    agent = Agent(instructions=prompt, tools=tools)
    if kit is not None:
        kit.bind(agent)
    return agent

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
        try:
            candidate = Agent(instructions=kit.voice_instructions(prompt), tools=[*kit.tools, *tools])
            kit.bind(candidate)
            return candidate
        except Exception as error:
            state.disable_hormones("Einrichten des Agenten", error)
    return Agent(instructions=prompt, tools=tools)

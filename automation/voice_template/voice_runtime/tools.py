"""Angefragte Sprachwerkzeuge prüfen und pro Anruf mit dem Auftrag verbinden."""

import re

CALLBACK = "n8n-callback"
KNOWLEDGE = "wissen-nachschlagen"
RUNTIME_TOOLS = (KNOWLEDGE, CALLBACK)


def names(profile, field):
    values = profile.get(field, [])
    if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
        raise ValueError(f"{field} benötigt eine Liste von Namen.")
    return values


def validate_requests(profile):
    connectors = names(profile, "connectors")
    unknown = sorted(set(names(profile, "tools_requested")).difference(RUNTIME_TOOLS))
    problems = []
    if connectors:
        problems.append("Codex-Leseadapter ohne registriertes Sprachwerkzeug: " + ", ".join(connectors))
    if unknown:
        problems.append("Sprachwerkzeug ohne Laufzeitadapter: " + ", ".join(unknown))
    if problems:
        raise ValueError(". ".join(problems))


def validate_tools(profile):
    validate_requests(profile)
    if CALLBACK in profile.get("tools_requested", []):
        tenant = profile.get("tenant_id")
        if not isinstance(tenant, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", tenant):
            raise ValueError("n8n-callback benötigt --tenant-id mit 1–63 Kleinbuchstaben, Ziffern oder Bindestrichen.")


def runtime_tools(profile, dispatch_metadata):
    validate_tools(profile)
    tools = []
    for name in dict.fromkeys(profile.get("tools_requested", [])):
        if name == KNOWLEDGE:
            from .knowledge import make_knowledge_tool

            tools.append(make_knowledge_tool(profile))
        elif name == CALLBACK:
            from .callback import build_callback_tool

            tools.append(build_callback_tool(profile["tenant_id"], dispatch_metadata))
    return tools

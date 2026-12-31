"""Mandantengebundener Rückrufauftrag für eine einzelne LiveKit-Sitzung."""

import json
import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

import aiohttp
from livekit.agents import RunContext, function_tool
from livekit.agents.llm import ChatMessage, FunctionTool


@dataclass(frozen=True)
class Assignment:
    tenant_id: str
    lead_id: str
    call_id: str

    @property
    def request_id(self) -> str:
        return str(uuid5(NAMESPACE_URL, f"urn:ds-voice:callback:v1:{self.tenant_id}:{self.call_id}"))


def _unique_keys(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Mehrdeutige JSON-Zuordnung.")
        fields[key] = value
    return fields


def _assignment(tenant_id: str, metadata: str | None) -> Assignment | None:
    if not isinstance(tenant_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", tenant_id):
        return None
    if not isinstance(metadata, str) or len(metadata) > 16384:
        return None
    try:
        doc = json.loads(metadata, object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError):
        return None
    binding = doc.get("callback") if isinstance(doc, dict) else None
    if not isinstance(binding, dict) or set(binding) != {"tenant_id", "lead_id", "call_id"}:
        return None
    if binding["tenant_id"] != tenant_id:
        return None
    for field in ("lead_id", "call_id"):
        if not isinstance(binding[field], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", binding[field]):
            return None
    return Assignment(**binding)


def _configured(url: str, token: str) -> bool:
    if not token or not token.isascii() or any(not 33 <= ord(ch) <= 126 for ch in token):
        return False
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 or ch == "\\" for ch in url):
        return False
    try:
        endpoint = urlsplit(url)
        return bool(
            endpoint.scheme == "https" and endpoint.hostname and endpoint.port != 0
            and endpoint.path not in ("", "/") and endpoint.username is None
            and endpoint.password is None and not endpoint.query and not endpoint.fragment
        )
    except ValueError:
        return False


def _caller_request(context: RunContext) -> tuple[str, str] | None:
    if context.speech_handle.interrupted or context.session.user_state != "listening":
        return None
    for item in reversed(context.session.history.items):
        if isinstance(item, ChatMessage) and item.role == "user":
            if item.interrupted:
                return None
            words = " ".join((item.text_content or "").casefold().split())
            if re.fullmatch(r"(?:ja,? ich möchte einen rückruf|yes,? i would like a callback)[.!]?", words):
                return "request", item.id
            if re.fullmatch(r"(?:wie ist der stand meines rückrufs|what is the status of my callback)[?.]?", words):
                return "status", item.id
            break
    return None


async def _exchange(url: str, token: str, assignment: Assignment, operation: str) -> str:
    body = {
        "operation": operation,
        "tenant_id": assignment.tenant_id,
        "call_id": assignment.call_id,
        "lead_id": assignment.lead_id,
    }
    headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": assignment.request_id}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3), trust_env=True,
                                         auto_decompress=False) as client:
            async with client.post(url, json=body, headers=headers, allow_redirects=False) as response:
                if response.status in (401, 403):
                    return "rejected"
                if response.status != 200 or response.content_type != "application/json":
                    return "unknown"
                raw = bytearray()
                async for chunk in response.content.iter_chunked(1024):
                    raw.extend(chunk)
                    if len(raw) > 2048:
                        return "unknown"
                receipt = json.loads(raw, object_pairs_hook=_unique_keys)
    except (aiohttp.ClientError, OSError, ValueError, RecursionError):
        return "unknown"
    if isinstance(receipt, dict) and receipt.get("request_id") == assignment.request_id:
        if receipt.get("status") in ("absent", "recorded", "rejected"):
            return receipt["status"]
    return "unknown"


_MESSAGES = {
    "recorded": "Der Rückrufauftrag ist eingetragen.",
    "not_recorded": "Zum Zeitpunkt der Abfrage liegt kein Rückrufauftrag vor.",
    "confirmation_required": "Für einen Rückruf ist die ausdrückliche Bestätigung der anrufenden Person erforderlich.",
    "unavailable": "Der Rückrufauftrag ist für diese Zuordnung nicht verfügbar. Biete einen menschlichen Kontakt an.",
    "unknown": "Der Stand ist unklar. Biete eine Statusprüfung mit derselben Auftragskennung oder menschlichen Kontakt an.",
}


def build_callback_tool(tenant_id: str, dispatch_metadata: str | None = None) -> FunctionTool:
    """Bindet den Betreiber-Mandanten und den serverseitigen Dispatch vor dem Modellaufruf."""
    assignment = _assignment(tenant_id, dispatch_metadata)
    url = os.environ.get("N8N_CALLBACK_URL", "")
    token = os.environ.get("N8N_CALLBACK_TOKEN", "")

    def result(status: str) -> dict[str, str]:
        answer = {"status": status, "message": _MESSAGES[status]}
        if assignment and status in ("recorded", "not_recorded", "unknown"):
            answer["request_id"] = assignment.request_id
        return answer

    @function_tool
    async def request_callback(context: RunContext) -> dict[str, str]:
        """Trage einen ausdrücklich bestätigten Rückruf ein oder prüfe auf Nachfrage seinen Status."""
        if assignment is None or not _configured(url, token):
            return result("unavailable")
        caller_request = _caller_request(context)
        if caller_request is None:
            return result("confirmation_required")
        status = await _exchange(url, token, assignment, "status")
        if status == "absent":
            if caller_request[0] == "status":
                return result("not_recorded")
            # Während der Statusprüfung kann die Person widerrufen oder das Gespräch abbrechen.
            if _caller_request(context) != caller_request:
                return result("confirmation_required")
            status = await _exchange(url, token, assignment, "request")
        if status == "recorded":
            return result("recorded")
        if status == "rejected":
            return result("unavailable")
        return result("unknown")

    return request_callback

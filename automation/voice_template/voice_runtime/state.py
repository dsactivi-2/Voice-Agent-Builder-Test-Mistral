"""Gesprächszustand mit einem eigenen optionalen Hormon-Controller pro Anruf."""

import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from voice_hormones import HormoneKit

from .language import language_code

HORMONE_PROFILES = {"verkauf": "stepsales_de", "support": "support_de", "recruiting": "recruiting_de"}
HORMONE_ROLES = ("aus", *HORMONE_PROFILES, "individuell")


def hormone_profile(profile):
    role = profile.get("gespraechsrolle", "aus")
    if role not in HORMONE_ROLES:
        raise ValueError("Unbekannte Gesprächsrolle.")
    if role == "aus":
        return None
    if role in HORMONE_PROFILES:
        if language_code(profile) != "de":
            raise ValueError(f"Das mitgelieferte Hormonprofil {role} verwendet Deutsch.")
        return HORMONE_PROFILES[role]

    try:
        from voice_hormones import HormoneProfile
    except ImportError as exc:
        raise ValueError("Für individuelle Profile zuerst das mitgelieferte voice-hormones-Wheel installieren.") from exc
    raw = profile.get("hormonprofil_toml")
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Für individuell fehlt die bestätigte TOML-Profildatei.")
    selected = HormoneProfile.from_dict(tomllib.loads(raw))
    if selected.language != language_code(profile):
        raise ValueError("Die Sprache des individuellen Hormonprofils muss zur Gesprächssprache passen.")
    return selected


@dataclass
class CallState:
    hormones: "HormoneKit | None" = None


def new_state(profile):
    selected = hormone_profile(profile)
    if selected is None:
        return CallState()
    from voice_hormones import install

    return CallState(hormones=install(selected, model="pipeline"))

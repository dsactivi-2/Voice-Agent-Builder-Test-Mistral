"""Gesprächssprache, Anrede, Begrüßung und Wortlaut der Rückrufbestätigung."""

LANGUAGES = {
    "de": {
        "addresses": ("du", "Sie"),
        "instruction": "Sprich Deutsch und verwende konsequent die Anrede {address}.",
        "greeting": "Begrüße die Person kurz auf Deutsch und stelle dich vor.",
        "confirmation": "Ja, ich möchte einen Rückruf.",
        "status_request": "Wie ist der Stand meines Rückrufs?",
    },
    "en": {
        "addresses": ("you",),
        "instruction": "Speak English throughout the call. Address the caller as {address}.",
        "greeting": "Greet the caller briefly in English and introduce yourself.",
        "confirmation": "Yes, I would like a callback.",
        "status_request": "What is the status of my callback?",
    },
}


def language_code(profile):
    code = profile.get("language", "de")
    if not isinstance(code, str) or code not in LANGUAGES:
        raise ValueError("Unbekannte Gesprächssprache. Verfügbar sind " + ", ".join(LANGUAGES))
    return code


def language_instructions(profile):
    language = LANGUAGES[language_code(profile)]
    if profile["address"] not in language["addresses"]:
        raise ValueError("Anrede für diese Sprache: " + " oder ".join(language["addresses"]))
    return language["instruction"].format(address=profile["address"])


def greeting(profile):
    return profile.get("greeting") or LANGUAGES[language_code(profile)]["greeting"]

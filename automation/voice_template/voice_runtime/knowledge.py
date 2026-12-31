"""Freigegebenes Wissen aus dem versionierten Profil für den Anruf aufbereiten."""


def knowledge_text(profile):
    sections = []
    if "knowledge" in profile:
        text = profile["knowledge"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Pflichtmodul fehlt: knowledge")
        sections.append(text)

    documents = profile.get("knowledge_sources", {})
    if not isinstance(documents, dict):
        raise ValueError("knowledge_sources benötigt Dateinamen mit UTF-8-Text.")
    for name, text in documents.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(text, str) or not text.strip():
            raise ValueError("Leere oder ungültige Wissensquelle: " + str(name))
        sections.append(f"[Quelle: {name}]\n{text}")

    if not sections:
        raise ValueError("Pflichtmodul fehlt: knowledge oder deklarierte Wissensquellen")
    result = "\n\n".join(sections)
    if len(result) > 16000:
        raise ValueError("Für dieses Profil maximal 16.000 Zeichen Produktwissen verwenden.")
    return result


def make_knowledge_tool(profile):
    from livekit.agents import function_tool

    from .lookup import lookup_knowledge as search_documents

    documents = dict(profile.get("knowledge_sources", {}))
    if "knowledge" in profile:
        documents["<Profilwissen>"] = profile["knowledge"]

    @function_tool
    async def lookup_knowledge(query: str) -> dict:
        """Suche nach einer Fachfrage in den freigegebenen Profilquellen und liefere passende Textstellen mit Dateinamen."""
        return search_documents(documents, query)

    return lookup_knowledge

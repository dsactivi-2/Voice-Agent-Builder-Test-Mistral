"""LiveKit-Inference-Kaskade mit den Modellkennungen und der Stimme aus dem Profil."""

from livekit.agents import AgentSession, inference
from livekit.plugins import silero

from .language import language_code


def create_session(profile, state):
    stt, tts = profile["stt"], profile["tts"]
    if "language" in profile:
        language = language_code(profile)
        stt_model, _, stt_language = stt.partition(":")
        tts_model, voice = tts.rsplit(":", 1)
        stt = inference.STT(model=stt_model, language=stt_language or language)
        tts = inference.TTS(model=tts_model, voice=voice, language=language)
    return AgentSession(
        stt=stt,
        llm=inference.LLM.from_model_string(profile["llm"]),
        tts=tts,
        vad=silero.VAD.load(),
        userdata=state,
    )

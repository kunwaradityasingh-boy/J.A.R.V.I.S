"""Step 1 tests: explanatory queries route to LLM and Whisper 'ur' retries with 'hi'."""

from types import SimpleNamespace

from jarvis.brain import Intent, IntentRouter
from jarvis.tools.builtins import parse_direct_command
from jarvis.voice.stt import WhisperSTT


def test_explanatory_queries_route_to_llm():
    router = IntentRouter()
    for sentence in ("how to send a message in python", "google kya hai"):
        assert router.route(sentence).intent == Intent.CHAT
        assert parse_direct_command(sentence) is None


def test_whisper_retries_urdu_as_hindi():
    stt = WhisperSTT()
    calls = []

    class _FakeModel:
        def transcribe(self, audio, **kwargs):
            calls.append(kwargs.get("language"))
            if kwargs.get("language") is None:
                return [SimpleNamespace(text="urdu-out", no_speech_prob=0.1, avg_logprob=-0.2)], SimpleNamespace(language="ur")
            return [SimpleNamespace(text="chrome kholo", no_speech_prob=0.1, avg_logprob=-0.2)], SimpleNamespace(language="hi")

    stt._model = _FakeModel()
    text, lang = stt.transcribe(None)
    assert calls == [None, "hi"]
    assert lang == "hi"
    assert text == "chrome kholo"

"""Phase 2 unit tests for jarvis.brain."""

from jarvis.brain import (
    Intent,
    IntentRouter,
    ModelRouter,
    build_system_prompt,
    detect_language,
)


def test_detect_language():
    assert detect_language("What is the weather today?") == "en"
    assert detect_language("आज मौसम कैसा है?") == "hi"
    assert detect_language("aaj mausam kaisa hai") == "hinglish"


def test_build_system_prompt_multilingual():
    assert "English" in build_system_prompt("en")
    assert "Hindi" in build_system_prompt("hi")
    assert "Hinglish" in build_system_prompt("hinglish")


def test_intent_and_model_routing():
    model_router = ModelRouter(default_local="qwen2.5:3b", complex_model="qwen2.5:14b")
    router = IntentRouter(model_router=model_router)

    assert router.route("bye").intent == Intent.EXIT
    assert router.route("check my cpu and battery").intent == Intent.DIRECT_TOOL

    plan_route = router.route("search python docs and then save it in my notes")
    assert plan_route.intent == Intent.AGENT_PLAN
    assert plan_route.model == "qwen2.5:14b"

    chat_route = router.route("Explain quantum computing simply")
    assert chat_route.intent == Intent.CHAT
    assert chat_route.model == "qwen2.5:3b"

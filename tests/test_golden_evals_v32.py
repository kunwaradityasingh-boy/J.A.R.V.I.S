"""Golden evaluation suite & tests for Phases 1-4 architectural upgrades."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jarvis.api import gateway
from jarvis.brain.router import Intent, IntentRouter, ModelRouter
from jarvis.core.exceptions import PermissionDeniedError
from jarvis.core.tracing import RequestTracer
from jarvis.integrations.hardware_bridge import HardwareBridge, HardwareBridgeConfig
from jarvis.integrations.mcp import MCPToolAdapter, MCPToolDescriptor
from jarvis.memory.db import MemoryStore
from jarvis.memory.rag import LocalRAGv2, RagChunk
from jarvis.security.auth import RateLimiter
from jarvis.security.secrets import get_secret
from jarvis.tools.permissions import RiskTier
from jarvis.tools.receipts import create_rollback_snapshot, issue_action_receipt
from jarvis.tools.routine_compiler import compile_routine
from jarvis.voice.streaming_tts import split_sentences, stream_speak_tokens
from scripts.backup import decrypt_bytes, encrypt_bytes


def test_phase1_cookie_exchange_single_use_and_audit_hash_chain(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("JARVIS_API_TOKEN", "cookie-owner-tok")
    monkeypatch.setattr(gateway, "_rate_limiter", RateLimiter(max_requests=50, window_sec=60.0))

    client = TestClient(gateway.app)
    r_code = client.post("/api/v1/auth/code", headers={"Authorization": "Bearer cookie-owner-tok"})
    assert r_code.status_code == 200
    code = r_code.json()["code"]

    r_ex = client.get(f"/auth/exchange?code={code}", follow_redirects=False)
    assert r_ex.status_code == 302
    set_cookie = r_ex.headers.get("set-cookie", "").lower()
    assert "httponly" in set_cookie and "samesite=strict" in set_cookie

    # Single-use: reusing the same code MUST fail
    assert client.get(f"/auth/exchange?code={code}", follow_redirects=False).status_code == 401

    # Audit SHA-256 hash chain detects tampering
    store = MemoryStore(tmp_path / "audit.db")
    store.log_tool_execution("pc", "get_time", 0, {}, True, "ok")
    store.log_tool_execution("pc", "add_note", 1, {"text": "hi"}, True, "ok")
    assert store.verify_audit_chain() == (True, None)

    store._conn.execute("UPDATE audit_logs SET status = 'tampered' WHERE id = 1")
    store._conn.commit()
    ok, bad_id = store.verify_audit_chain()
    assert ok is False and bad_id == 1


def test_phase1_keyring_fallback_and_encrypted_backup():
    assert get_secret("DEFINITELY_UNSET_JARVIS_SECRET_XYZ", "fallback") == "fallback"
    blob = encrypt_bytes(b"secret-sqlite-bytes", "strong-passphrase")
    assert decrypt_bytes(blob, "strong-passphrase") == b"secret-sqlite-bytes"
    with pytest.raises(ValueError):
        decrypt_bytes(blob, "wrong-passphrase")


def test_phase2_model_router_and_streaming_tts():
    mr = ModelRouter(default_local="qwen2.5:3b", complex_model="qwen2.5:14b")
    assert mr.select_model("hi", Intent.CHAT) == "qwen2.5:3b"
    assert mr.select_model("do step 1 and then step 2", Intent.AGENT_PLAN) == "qwen2.5:14b"
    assert mr.resolve_available_model("qwen2.5:14b", {"qwen2.5:3b"}) == "qwen2.5:3b"

    complete, rem = split_sentences("Hello Sir. How are you? Working ")
    assert complete == ["Hello Sir.", "How are you?"]
    assert rem == "Working "

    spoken: list[str] = []
    stream_speak_tokens(iter(["First sentence. ", "Second one!"]), spoken.append)
    assert spoken == ["First sentence.", "Second one!"]


def test_phase3_tracing_receipts_and_mcp(tmp_path: Path):
    trace_file = tmp_path / "traces.jsonl"
    tracer = RequestTracer(log_path=trace_file)
    sp = tracer.start_span("stt", model="small")
    tracer.record(sp, chars=12)
    lines = [json.loads(line) for line in trace_file.read_text(encoding="utf-8").splitlines()]
    assert lines[0]["name"] == "stt" and lines[0]["attributes"]["chars"] == 12

    target = tmp_path / "doc.txt"
    target.write_text("original", encoding="utf-8")
    snap = create_rollback_snapshot(target, tmp_path / "snaps")
    assert snap is not None and snap.read_text(encoding="utf-8") == "original"

    mem = MemoryStore(tmp_path / "rc.db")
    receipt = issue_action_receipt("write_file", RiskTier.SAFE_MUTATE, str(target), memory=mem)
    assert len(receipt.sha256_hash) == 64
    assert mem.verify_audit_chain() == (True, None)

    mcp = MCPToolAdapter()
    fq = mcp.register_mcp_tool(
        MCPToolDescriptor(server="git", name="force_push", description="danger", risk_tier=RiskTier.DESTRUCTIVE),
        lambda: "pushed",
    )
    with pytest.raises(PermissionDeniedError):
        mcp.invoke(fq, confirmed=False)
    assert mcp.invoke(fq, confirmed=True) == "pushed"


def test_phase4_routine_compiler_strict_citations_and_hardware_bridge(tmp_path: Path):
    routine = compile_routine("study", "chrome kholo phir notepad kholo")
    assert [s.tool for s in routine.steps] == ["open_app", "open_app"]
    assert "chrome" in routine.to_json()

    with pytest.raises((PermissionDeniedError, ValueError)):
        compile_routine("bad", "open cmd")

    rag = LocalRAGv2(tmp_path / "docs")
    chunks = [RagChunk(source="dbms.pdf", chunk_index=0, score=3, text="Normalization reduces redundancy in databases.", page=4)]
    good = rag.verify_answer_citations("Normalization reduces redundancy.", chunks)
    assert good["supported"] is True and good["citations"] == ["dbms.pdf#page-4"]
    bad = rag.verify_answer_citations("Cricket world cup trophy winner.", chunks)
    assert bad["supported"] is False and bad["warning"] != ""

    hb_off = HardwareBridge(HardwareBridgeConfig(enabled=False))
    with pytest.raises(PermissionDeniedError):
        hb_off.validate_mqtt_topic("home/light")

    hb_on = HardwareBridge(HardwareBridgeConfig(enabled=True, allowed_topics=frozenset({"printer/status"})))
    assert hb_on.validate_mqtt_topic("printer/status") == "printer/status"
    with pytest.raises(PermissionDeniedError):
        hb_on.validate_mqtt_topic("printer/hack")


@pytest.mark.parametrize(
    ("utterance", "expected_intent"),
    [
        ("what is the time", Intent.DIRECT_TOOL),
        ("क्रोम खोलो", Intent.DIRECT_TOOL),
        ("aaj ka schedule kya hai", Intent.DIRECT_TOOL),
        ("battery kaise kaam karti hai", Intent.CHAT),
        ("bye jarvis", Intent.EXIT),
    ],
)
def test_golden_multilingual_routing(utterance: str, expected_intent: Intent):
    assert IntentRouter().route(utterance).intent == expected_intent

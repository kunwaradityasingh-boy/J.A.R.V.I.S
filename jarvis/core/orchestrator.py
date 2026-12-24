"""Central AI Orchestrator unifying Brain, Memory, RAG, and ToolRegistry."""

from __future__ import annotations

from dataclasses import dataclass

from jarvis.brain import Intent, IntentRouter, build_system_prompt, detect_language
from jarvis.core.config import JarvisConfig, get_config
from jarvis.memory import LocalRAGv2, MemoryStore
from jarvis.tools.registry import ToolRegistry


@dataclass(frozen=True)
class OrchestratorResponse:
    """Structured response from JarvisOrchestrator."""

    text: str
    lang: str
    intent: Intent
    model: str


class JarvisOrchestrator:
    """Single shared orchestrator for CLI, Desktop, and Web interfaces."""

    def __init__(
        self,
        config: JarvisConfig | None = None,
        memory: MemoryStore | None = None,
        rag: LocalRAGv2 | None = None,
        registry: ToolRegistry | None = None,
        router: IntentRouter | None = None,
    ):
        self.config = config or get_config()
        self.memory = memory or MemoryStore(self.config.db_path)
        self.rag = rag or LocalRAGv2(self.config.docs_dir)
        self.registry = registry or ToolRegistry(memory=self.memory)
        self.router = router or IntentRouter()

    def handle_text(self, text: str, session_id: str = "default") -> OrchestratorResponse:
        """Process user text through language detection, routing, memory, and RAG."""
        lang = detect_language(text)
        decision = self.router.route(text)
        self.memory.save_message(session_id, "user", text, lang=lang)

        if decision.intent == Intent.EXIT:
            reply = "Goodbye, Aditya Sir. Shutting down."
            self.memory.save_message(session_id, "assistant", reply, lang=lang)
            return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

        rag_ctx = self.rag.format_context(text, top_k=2)
        _sys_prompt = build_system_prompt(lang=lang)
        reply = f"[{decision.model} | {lang}] Ready to assist, Sir."
        if rag_ctx:
            reply += f"\nContext:\n{rag_ctx[:400]}"

        self.memory.save_message(session_id, "assistant", reply, lang=lang)
        return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

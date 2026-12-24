"""Central AI Orchestrator unifying Brain, Memory, RAG, and ToolRegistry."""

from __future__ import annotations

from dataclasses import dataclass

from jarvis.brain import Intent, IntentRouter, build_system_prompt, detect_language
from jarvis.brain.llm import OllamaClient
from jarvis.core.config import JarvisConfig, get_config
from jarvis.core.exceptions import LLMConnectionError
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
        llm: OllamaClient | None = None,
    ):
        self.config = config or get_config()
        self.memory = memory or MemoryStore(self.config.db_path)
        self.rag = rag or LocalRAGv2(self.config.docs_dir)
        self.registry = registry or ToolRegistry(memory=self.memory)
        self.router = router or IntentRouter()
        self.llm = llm or OllamaClient(host=self.config.ollama_host)

    def handle_text(self, text: str, session_id: str = "default") -> OrchestratorResponse:
        """Process user text through language detection, routing, memory, RAG, and LLM."""
        lang = detect_language(text)
        decision = self.router.route(text)
        self.memory.save_message(session_id, "user", text, lang=lang)

        if decision.intent == Intent.EXIT:
            reply = "Goodbye, Aditya Sir. Shutting down."
            self.memory.save_message(session_id, "assistant", reply, lang=lang)
            return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

        rag_ctx = self.rag.format_context(text, top_k=2)
        sys_prompt = build_system_prompt(lang=lang)
        history = self.memory.load_session_messages(session_id, limit=self.config.max_history_messages)
        user_content = f"{text}\n\n[Local Context:\n{rag_ctx[:800]}]" if rag_ctx else text
        messages = [{"role": "system", "content": sys_prompt}, *history[:-1], {"role": "user", "content": user_content}]

        try:
            reply = self.llm.chat(model=decision.model, messages=messages) or "I am ready, Sir."
        except LLMConnectionError:
            reply = f"[{decision.model} | {lang}] Local LLM is offline right now, Sir."

        self.memory.save_message(session_id, "assistant", reply, lang=lang)
        return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

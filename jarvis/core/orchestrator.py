"""Central AI Orchestrator unifying Brain, Memory, RAG, and ToolRegistry."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterator

from jarvis.brain import Intent, IntentRouter, build_system_prompt, detect_language
from jarvis.brain.llm import OllamaClient
from jarvis.brain.planner import parse_structured_plan
from jarvis.core.config import JarvisConfig, get_config
from jarvis.core.exceptions import LLMConnectionError, PermissionDeniedError
from jarvis.memory import LocalRAGv2, MemoryStore
from jarvis.tools.builtins import parse_direct_command, register_builtin_tools
from jarvis.tools.registry import ToolRegistry


@dataclass(frozen=True)
class OrchestratorResponse:
    """Structured response from JarvisOrchestrator."""

    text: str
    lang: str
    intent: Intent
    model: str
    tool_used: str | None = None


_RAG_TRIGGER_WORDS = ("doc", "file", "architecture", "prd", "srs", "project", "spec")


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
        notify_fn: Callable[[str], Any] | None = None,
        routines: dict[str, list[str]] | None = None,
    ):
        self.config = config or get_config()
        self.memory = memory or MemoryStore(self.config.db_path)
        self.rag = rag or LocalRAGv2(self.config.docs_dir)
        self.routines = routines if routines is not None else {}
        self.registry = registry or ToolRegistry(memory=self.memory)
        if registry is None:
            register_builtin_tools(
                self.registry,
                self.memory,
                notify_fn=notify_fn,
                routines=self.routines,
            )
        self.router = router or IntentRouter()
        self.llm = llm or OllamaClient(host=self.config.ollama_host)

    def _run_direct_tool(
        self, text: str, *, device_id: str, confirmed: bool
    ) -> tuple[str, str] | None:
        parsed = parse_direct_command(text, routines=self.routines)
        if not parsed:
            return None
        tool_name, kwargs = parsed
        try:
            result = self.registry.execute(
                tool_name, device_id=device_id, confirmed=confirmed, **kwargs
            )
            return tool_name, str(result)
        except PermissionDeniedError as exc:
            return tool_name, f"Action blocked for safety, Aditya Sir: {exc}"
        except Exception as exc:
            return tool_name, f"Tool '{tool_name}' failed: {exc}"

    def _run_agent_plan(
        self, goal: str, model: str, *, device_id: str, confirmed: bool
    ) -> str | None:
        plan_prompt = (
            "Break this user request into a JSON array of steps. "
            "Allowed actions: "
            '{"action": "search_web", "query": "..."}, '
            '{"action": "add_note", "text": "..."}, '
            '{"action": "open_url", "url": "..."}, '
            '{"action": "open_app", "app": "..."}. '
            "Return ONLY a valid JSON array, no markdown.\n"
            f"Request: {goal}"
        )
        try:
            raw = self.llm.chat(model=model, messages=[{"role": "user", "content": plan_prompt}])
        except LLMConnectionError:
            return None
        steps = parse_structured_plan(raw, max_steps=self.config.max_agent_steps)
        if not steps:
            return None
        results: list[str] = []
        for step in steps:
            action = step.action
            if action == "search":
                action = "search_web"
            elif action == "note":
                action = "add_note"
            try:
                out = self.registry.execute(
                    action, device_id=device_id, confirmed=confirmed, **step.params
                )
                results.append(str(out))
            except (PermissionDeniedError, KeyError, TypeError) as exc:
                results.append(f"Blocked '{action}': {exc}")
        return "Completed multi-step task, Aditya Sir: " + "; ".join(results) if results else None

    def _build_messages(
        self, text: str, session_id: str, lang: str, context: str = ""
    ) -> list[dict[str, str]]:
        needs_rag = any(w in text.lower() for w in _RAG_TRIGGER_WORDS)
        rag_ctx = self.rag.format_context(text, top_k=2) if needs_rag else ""
        sys_prompt = build_system_prompt(lang=lang)
        history = self.memory.load_session_messages(session_id, limit=min(6, self.config.max_history_messages))
        parts: list[str] = [text]
        if context.strip():
            parts.append(f"[Untrusted Context:\n{context.strip()[:1500]}]")
        if rag_ctx:
            parts.append(f"[Local Context:\n{rag_ctx[:500]}]")
        user_content = "\n\n".join(parts)
        return [{"role": "system", "content": sys_prompt}, *history[:-1], {"role": "user", "content": user_content}]

    def handle_text(
        self,
        text: str,
        session_id: str = "default",
        *,
        device_id: str = "pc-local",
        confirmed: bool = False,
        context: str = "",
    ) -> OrchestratorResponse:
        """Process user text through language detection, routing, tools, memory, RAG, and LLM.

        `context` (e.g. clipboard, active window title) is sent ONLY to the LLM as
        untrusted data and is NEVER passed to routing or tool parsing.
        """
        lang = detect_language(text)
        decision = self.router.route(text)
        self.memory.save_message(session_id, "user", text, lang=lang)

        if decision.intent == Intent.EXIT:
            reply = "Goodbye, Aditya Sir. Shutting down."
            self.memory.save_message(session_id, "assistant", reply, lang=lang)
            return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

        if decision.intent == Intent.DIRECT_TOOL:
            tool_res = self._run_direct_tool(text, device_id=device_id, confirmed=confirmed)
            if tool_res is not None:
                tool_name, reply = tool_res
                self.memory.save_message(session_id, "assistant", reply, lang=lang)
                return OrchestratorResponse(
                    text=reply, lang=lang, intent=decision.intent, model=decision.model, tool_used=tool_name
                )

        if decision.intent == Intent.AGENT_PLAN:
            plan_reply = self._run_agent_plan(text, decision.model, device_id=device_id, confirmed=confirmed)
            if plan_reply is not None:
                self.memory.save_message(session_id, "assistant", plan_reply, lang=lang)
                return OrchestratorResponse(
                    text=plan_reply, lang=lang, intent=decision.intent, model=decision.model, tool_used="agent_plan"
                )

        messages = self._build_messages(text, session_id, lang, context=context)
        try:
            reply = self.llm.chat(model=decision.model, messages=messages) or "I am ready, Aditya Sir."
        except LLMConnectionError:
            reply = f"[{decision.model} | {lang}] Local LLM is offline right now, Aditya Sir."

        self.memory.save_message(session_id, "assistant", reply, lang=lang)
        return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

    def stream_text(
        self,
        text: str,
        session_id: str = "default",
        *,
        device_id: str = "web-client",
        confirmed: bool = False,
        context: str = "",
    ) -> Iterator[str]:
        """Stream response tokens for Web/SSE clients through the same orchestrator pipeline."""
        lang = detect_language(text)
        decision = self.router.route(text)
        self.memory.save_message(session_id, "user", text, lang=lang)

        if decision.intent == Intent.EXIT:
            reply = "Goodbye, Aditya Sir. Shutting down."
            self.memory.save_message(session_id, "assistant", reply, lang=lang)
            yield reply
            return

        if decision.intent == Intent.DIRECT_TOOL:
            tool_res = self._run_direct_tool(text, device_id=device_id, confirmed=confirmed)
            if tool_res is not None:
                _, reply = tool_res
                self.memory.save_message(session_id, "assistant", reply, lang=lang)
                yield reply
                return

        if decision.intent == Intent.AGENT_PLAN:
            plan_reply = self._run_agent_plan(text, decision.model, device_id=device_id, confirmed=confirmed)
            if plan_reply is not None:
                self.memory.save_message(session_id, "assistant", plan_reply, lang=lang)
                yield plan_reply
                return

        messages = self._build_messages(text, session_id, lang, context=context)
        chunks: list[str] = []
        try:
            for token in self.llm.stream(model=decision.model, messages=messages):
                chunks.append(token)
                yield token
        except LLMConnectionError:
            fallback = f"[{decision.model} | {lang}] Local LLM is offline right now, Aditya Sir."
            chunks.append(fallback)
            yield fallback

        final = "".join(chunks).strip()
        if final:
            self.memory.save_message(session_id, "assistant", final, lang=lang)

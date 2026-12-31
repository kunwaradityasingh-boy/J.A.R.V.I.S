"""Central AI Orchestrator unifying Brain, Memory, RAG, and ToolRegistry."""

from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass
from typing import Any, Callable, Iterator

from jarvis.brain import Intent, IntentRouter, build_system_prompt, detect_language
from jarvis.brain.cloud_fallback import FreeCloudLLMClient
from jarvis.brain.llm import OllamaClient
from jarvis.brain.planner import parse_structured_plan
from jarvis.brain.tool_calling import (
    execute_llm_tool_call,
    list_safe_llm_tools,
    parse_llm_tool_call,
)
from jarvis.core.config import JarvisConfig, get_config
from jarvis.core.mission_control import MissionControl
from jarvis.core.exceptions import LLMConnectionError, PermissionDeniedError
from jarvis.integrations.telegram import BLOCKED_TELEGRAM_TOOLS
from jarvis.memory import LocalRAGv2, MemoryStore
from jarvis.memory.quiz import ExamQuizSession
from jarvis.security.auth import ApprovalManager, EmergencyStop
from jarvis.tools.builtins import (
    normalize_devanagari_command,
    parse_direct_command,
    register_builtin_tools,
)
from jarvis.tools.helpers import build_clipboard_prompt, detect_clipboard_action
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
_WEB_LOOKUP_RE = re.compile(
    r"\b(who is|where is|full address|address of|details (?:of|about)|tell me|what is|how much|how many|"
    r"capital of|president of|prime minister|pmo of|pm of|chief minister|population of|"
    r"current|latest|gdp|economy|news|price|rate|score|stock|gold|bitcoin|live|rupee|dollar|kitna|taaza)\b",
    re.IGNORECASE,
)
_STUDY_MODE_RE = re.compile(
    r"\b(study mode|from my notes|according to my notes|mere notes se|search my notes)\b",
    re.IGNORECASE,
)
_QUIZ_START_RE = re.compile(
    r"\b(start quiz|quiz mode|exam quiz|take a quiz|quiz start)\b",
    re.IGNORECASE,
)
_QUIZ_STOP_RE = re.compile(
    r"\b(stop quiz|quit quiz|end quiz|quiz stop|quiz band)\b",
    re.IGNORECASE,
)
_ADD_LAST_LIST_TO_TODO_RE = re.compile(
    r"\b(add|put|save)\b.*\b(list|points?|items?|these|those|above)\b.*\b(to[- ]?do|todo|tasks?)\b",
    re.IGNORECASE,
)


def is_study_query(text: str) -> bool:
    """Return True when the user asks for Study Mode Q&A over local notes."""
    return bool(_STUDY_MODE_RE.search(text))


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
        emergency_stop: EmergencyStop | None = None,
        approvals: ApprovalManager | None = None,
    ):
        self.config = config or get_config()
        self.memory = memory or MemoryStore(self.config.db_path)
        self.rag = rag or LocalRAGv2(self.config.docs_dir)
        self.routines = routines if routines is not None else {}
        self.emergency_stop = emergency_stop or EmergencyStop()
        self.approvals = approvals or ApprovalManager()
        self.registry = registry or ToolRegistry(memory=self.memory, emergency_stop=self.emergency_stop)
        self.missions = MissionControl(
            self.registry,
            memory=self.memory,
            approvals=self.approvals,
            emergency_stop=self.emergency_stop,
        )
        if registry is None:
            register_builtin_tools(
                self.registry,
                self.memory,
                notify_fn=notify_fn,
                routines=self.routines,
            )
        self.router = router or IntentRouter()
        self.llm = llm or OllamaClient(host=self.config.ollama_host)
        self.cloud_llm = FreeCloudLLMClient()
        self._quiz_lock = threading.Lock()
        self._quiz_sessions: dict[str, ExamQuizSession] = {"default": ExamQuizSession(self.rag)}

    @property
    def quiz(self) -> ExamQuizSession:
        """Backward-compatible access to the default ExamQuizSession."""
        return self._get_quiz_session("default")

    def _get_quiz_session(self, session_id: str) -> ExamQuizSession:
        with self._quiz_lock:
            if session_id not in self._quiz_sessions:
                self._quiz_sessions[session_id] = ExamQuizSession(self.rag)
            return self._quiz_sessions[session_id]

    @staticmethod
    def _is_telegram_device(device_id: str) -> bool:
        return device_id.strip().lower().startswith("telegram")

    _OWNER_ONLY_TOOLS = frozenset(
        {
            "open_app",
            "open_url",
            "analyze_screen",
            "find_files",
            "open_safe_file",
            "whatsapp_draft",
            "run_routine",
            "learn_routine",
            "run_terminal",
            "get_system_health",
            "media_control",
            "volume_control",
            "play_youtube",
            "daily_briefing",
            "get_schedule",
        }
    )

    _USER_SCOPED_TOOLS = frozenset(
        {
            "get_notes",
            "add_note",
            "schedule_reminder",
            "list_reminders",
            "cancel_reminder",
            "add_todo",
            "list_todos",
            "cancel_todo",
        }
    )

    def _run_user_scoped_tool(self, tool_name: str, kwargs: dict[str, Any], owner_id: str) -> str:
        """Execute user-owned note/reminder/todo tools strictly scoped to owner_id."""
        if tool_name == "get_notes":
            notes = self.memory.get_notes(limit=int(kwargs.get("limit", 5)), owner_id=owner_id)
            return "Your recent notes: " + "; ".join(notes) if notes else "You have no saved notes."
        if tool_name == "add_note":
            txt = str(kwargs.get("text", "")).strip()
            self.memory.add_note(txt, owner_id=owner_id)
            return f"Note saved: {txt}"
        if tool_name == "list_reminders":
            items = self.memory.list_reminders(owner_id=owner_id)
            if not items:
                return "You have no pending reminders."
            return "Pending reminders: " + "; ".join(f"#{r['id']}: {r['message']}" for r in items)
        if tool_name == "cancel_reminder":
            rid = int(kwargs["reminder_id"])
            return f"Reminder #{rid} cancelled." if self.memory.cancel_reminder(rid, owner_id=owner_id) else f"Reminder #{rid} not found."
        if tool_name == "add_todo":
            title = str(kwargs.get("title", "")).strip()
            tid = self.memory.add_todo(title, owner_id=owner_id)
            return f"To-do #{tid} added: {title}"
        if tool_name == "list_todos":
            items = self.memory.list_todos(owner_id=owner_id)
            if not items:
                return "You have no pending to-dos."
            return "Pending to-dos: " + "; ".join(f"#{t['id']}: {t['title']}" for t in items)
        if tool_name == "cancel_todo":
            tid = int(kwargs["todo_id"])
            return f"To-do #{tid} cancelled." if self.memory.cancel_todo(tid, owner_id=owner_id) else f"To-do #{tid} not found."
        if tool_name == "schedule_reminder":
            from datetime import datetime, timedelta, timezone

            delay = int(kwargs.get("delay_seconds", 60))
            msg = str(kwargs.get("message", "")).strip()
            due_at = (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()
            rid = self.memory.add_reminder(msg, due_at, owner_id=owner_id)
            return f"Reminder #{rid} saved for {delay} seconds."
        raise PermissionDeniedError(f"Unsupported user-scoped tool: {tool_name}")

    def _check_telegram_tool_block(self, tool_name: str, device_id: str) -> None:
        if self._is_telegram_device(device_id) and tool_name in BLOCKED_TELEGRAM_TOOLS:
            raise PermissionDeniedError(
                f"Tool '{tool_name}' is blocked over Telegram for security."
            )

    def _run_direct_tool(
        self, text: str, *, device_id: str, confirmed: bool, owner_id: str = "owner"
    ) -> tuple[str, str] | None:
        parsed = parse_direct_command(text, routines=self.routines if owner_id == "owner" else None)
        if not parsed:
            return None
        tool_name, kwargs = parsed
        try:
            self._check_telegram_tool_block(tool_name, device_id)
            if owner_id != "owner":
                if tool_name in self._OWNER_ONLY_TOOLS:
                    raise PermissionDeniedError(
                        f"Tool '{tool_name}' is restricted to the host owner."
                    )
                if tool_name in self._USER_SCOPED_TOOLS:
                    out = self._run_user_scoped_tool(tool_name, kwargs, owner_id)
                    self.memory.log_tool_execution(device_id, tool_name, 1, kwargs, True, f"ok:owner={owner_id}")
                    return tool_name, out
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
                self._check_telegram_tool_block(action, device_id)
                out = self.registry.execute(
                    action, device_id=device_id, confirmed=confirmed, **step.params
                )
                results.append(str(out))
            except (PermissionDeniedError, KeyError, TypeError) as exc:
                results.append(f"Blocked '{action}': {exc}")
        return "Completed multi-step task, Aditya Sir: " + "; ".join(results) if results else None

    def _build_messages(
        self, text: str, session_id: str, lang: str, context: str = "", owner_id: str = "owner"
    ) -> list[dict[str, str]]:
        needs_rag = owner_id == "owner" and any(w in text.lower() for w in _RAG_TRIGGER_WORDS)
        rag_ctx = self.rag.format_context(text, top_k=2) if needs_rag else ""
        web_ctx = ""
        if _WEB_LOOKUP_RE.search(text):
            try:
                from jarvis.tools.web import search_duckduckgo

                results = search_duckduckgo(text, max_results=2)
                if results:
                    web_ctx = "\n".join(f"- {r.title} ({r.source}): {r.snippet}" for r in results)
            except Exception:
                web_ctx = ""
        sys_prompt = build_system_prompt(lang=lang)
        history = self.memory.load_session_messages(
            session_id, limit=min(6, self.config.max_history_messages), owner_id=owner_id
        )
        parts: list[str] = [text]
        if context.strip():
            parts.append(f"[Untrusted Context:\n{context.strip()[:1500]}]")
        if web_ctx:
            parts.append(f"[Untrusted Web Context:\n{web_ctx[:1400]}]")
        if rag_ctx:
            parts.append(f"[Local Context:\n{rag_ctx[:500]}]")
        user_content = "\n\n".join(parts)
        return [{"role": "system", "content": sys_prompt}, *history[:-1], {"role": "user", "content": user_content}]

    def announce_missed_reminders(self, now_iso: str | None = None) -> list[str]:
        """Return and mark overdue unannounced reminders so each fires only once."""
        missed = self.memory.pop_missed_reminders(now_iso=now_iso)
        return [
            f"Missed reminder #{r['id']}, Aditya Sir: {r['message']}"
            for r in missed
        ]

    def study_qa(self, question: str, lang: str = "en") -> str:
        """Answer a Study Mode question strictly from JARVIS_DATA_DIR/docs with citations."""
        chunks = self.rag.search(question, top_k=3)
        if not chunks:
            return (
                "I could not find the answer in your notes (JARVIS_DATA_DIR/docs), Aditya Sir."
            )
        citations = ", ".join(dict.fromkeys(c.citation() for c in chunks))
        ctx = "\n\n".join(f"[{c.citation()}]\n{c.text}" for c in chunks)
        sys_prompt = (
            build_system_prompt(lang=lang)
            + " STUDY MODE RULE: Answer ONLY using the provided notes below. "
            "Cite the exact source file and page number (e.g. [file.pdf#page-2]). "
            "If the provided notes do not contain the answer, say clearly that it is not in your notes."
        )
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": f"Question: {question}\n\n[Study Notes:\n{ctx[:1800]}]"},
        ]
        try:
            answer = self.llm.chat(model=self.config.ollama_model, messages=messages)
            if answer:
                if citations not in answer and all(c.source not in answer for c in chunks):
                    return f"{answer}\n\nSources: {citations}"
                return answer
        except LLMConnectionError:
            pass
        return f"From your notes ({citations}):\n{chunks[0].text[:400]}"

    def try_llm_tool_call(
        self,
        text: str,
        *,
        device_id: str = "pc-local",
        confirmed: bool = False,
    ) -> tuple[str, str] | None:
        """Let Ollama pick a safe registered tool using ONLY user text (never untrusted context)."""
        allowed = list_safe_llm_tools(self.registry)
        if self._is_telegram_device(device_id):
            allowed = frozenset(name for name in allowed if name not in BLOCKED_TELEGRAM_TOOLS)
        if not allowed:
            return None
        tool_list = ", ".join(sorted(allowed))
        prompt = (
            "Choose at most one registered tool to satisfy the user request. "
            f"Allowed tools: {tool_list}. "
            'Return ONLY JSON: {"tool": "<name>", "args": {...}} or {"tool": null}.\n'
            f"User request: {text}"
        )
        try:
            raw = self.llm.chat(
                model=self.config.ollama_model,
                messages=[{"role": "user", "content": prompt}],
            )
        except LLMConnectionError:
            return None
        call = parse_llm_tool_call(raw, allowed)
        if call is None:
            return None
        try:
            self._check_telegram_tool_block(call.tool_name, device_id)
            out = execute_llm_tool_call(
                call, self.registry, device_id=device_id, confirmed=confirmed
            )
            return call.tool_name, out
        except (PermissionDeniedError, KeyError, TypeError) as exc:
            return call.tool_name, f"Action blocked for safety, Aditya Sir: {exc}"

    def _handle_clipboard_helper(
        self, text: str, action: str, session_id: str, lang: str, context: str
    ) -> str:
        """Run explain/translate/summarize strictly over untrusted clipboard context."""
        if not context.strip() or "clipboard is empty" in context.lower():
            return "Your clipboard is empty, Aditya Sir. Please copy some text first."
        instruction = build_clipboard_prompt(action)
        messages = self._build_messages(f"{instruction}\n\nUser request: {text}", session_id, lang, context=context)
        try:
            return self.llm.chat(model=self.config.ollama_model, messages=messages) or "I am ready, Aditya Sir."
        except LLMConnectionError:
            return f"[{self.config.ollama_model} | {lang}] Local LLM is offline right now, Aditya Sir."

    def _handle_quiz_turn(self, text: str, session_id: str = "default") -> str | None:
        quiz = self._get_quiz_session(session_id)
        norm = normalize_devanagari_command(text).lower().strip()
        if _QUIZ_STOP_RE.search(norm):
            return quiz.stop()
        if quiz.active:
            return quiz.submit_answer(norm)
        if _QUIZ_START_RE.search(norm):
            m = re.search(r"\b(?:on|about|from)\s+(.+)", text, re.IGNORECASE)
            topic = m.group(1).strip() if m else ""
            return quiz.start(topic)
        return None

    def _add_last_list_to_todos(self, session_id: str, owner_id: str = "owner") -> str | None:
        """If the user asks to save the previous assistant list into to-dos, persist every item in SQLite."""
        history = self.memory.load_session_messages(session_id, limit=8, owner_id=owner_id)
        last_assistant = ""
        for msg in reversed(history):
            if msg.get("role") == "assistant" and msg.get("content", "").strip():
                last_assistant = msg["content"]
                break
        if not last_assistant:
            return None
        items: list[str] = []
        for line in last_assistant.splitlines():
            m = re.match(r"^\s*(?:\d+[.)]|[-*•])\s+(.+?)\s*$", line)
            if not m:
                continue
            cleaned = re.sub(r"\*\*", "", m.group(1)).split(":", 1)[0].strip()
            if cleaned and len(cleaned) <= 120:
                items.append(cleaned)
        if not items:
            return None
        saved_ids = [self.memory.add_todo(item, owner_id=owner_id) for item in items[:15]]
        return (
            f"Saved {len(saved_ids)} items from the previous list into your to-do list, Aditya Sir: "
            + ", ".join(items[:15])
            + "."
        )

    def handle_text(
        self,
        text: str,
        session_id: str = "default",
        *,
        owner_id: str = "owner",
        device_id: str = "pc-local",
        confirmed: bool = False,
        context: str = "",
        use_llm_tool_calling: bool | None = None,
    ) -> OrchestratorResponse:
        """Process user text through language detection, routing, tools, memory, RAG, and LLM.

        `context` (e.g. clipboard, active window title) is sent ONLY to the LLM as
        untrusted data and is NEVER passed to routing or tool parsing.
        """
        if use_llm_tool_calling is None:
            use_llm_tool_calling = os.environ.get("JARVIS_LLM_TOOLS", "0").strip() == "1"
        lang = detect_language(text)
        decision = self.router.route(text)
        self.memory.save_message(session_id, "user", text, lang=lang, owner_id=owner_id)

        if decision.intent == Intent.EXIT:
            reply = "Goodbye, Aditya Sir. Shutting down."
            self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
            return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

        if self.emergency_stop.triggered:
            reply = f"Emergency Stop is active ({self.emergency_stop.reason or 'halted'}). Owner reset required before running actions."
            self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
            return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model, tool_used="emergency_stop")

        quiz_reply = self._handle_quiz_turn(text, session_id=session_id)
        if quiz_reply is not None:
            self.memory.save_message(session_id, "assistant", quiz_reply, lang=lang, owner_id=owner_id)
            return OrchestratorResponse(
                text=quiz_reply, lang=lang, intent=Intent.DIRECT_TOOL, model=decision.model, tool_used="exam_quiz"
            )

        clip_action = detect_clipboard_action(text)
        if clip_action is not None:
            reply = self._handle_clipboard_helper(text, clip_action, session_id, lang, context)
            self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
            return OrchestratorResponse(
                text=reply, lang=lang, intent=Intent.CHAT, model=decision.model
            )

        if _ADD_LAST_LIST_TO_TODO_RE.search(text):
            batch_reply = self._add_last_list_to_todos(session_id, owner_id=owner_id)
            if batch_reply is not None:
                self.memory.save_message(session_id, "assistant", batch_reply, lang=lang, owner_id=owner_id)
                return OrchestratorResponse(
                    text=batch_reply, lang=lang, intent=Intent.DIRECT_TOOL, model=decision.model, tool_used="add_todo_batch"
                )

        if decision.intent != Intent.AGENT_PLAN and is_study_query(text):
            reply = self.study_qa(text, lang=lang)
            self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
            return OrchestratorResponse(
                text=reply, lang=lang, intent=Intent.DIRECT_TOOL, model=decision.model, tool_used="study_qa"
            )

        if decision.intent == Intent.DIRECT_TOOL:
            tool_res = self._run_direct_tool(text, device_id=device_id, confirmed=confirmed, owner_id=owner_id)
            if tool_res is not None:
                tool_name, reply = tool_res
                self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
                return OrchestratorResponse(
                    text=reply, lang=lang, intent=decision.intent, model=decision.model, tool_used=tool_name
                )

        if decision.intent == Intent.AGENT_PLAN and owner_id == "owner":
            plan_reply = self._run_agent_plan(text, decision.model, device_id=device_id, confirmed=confirmed)
            if plan_reply is not None:
                self.memory.save_message(session_id, "assistant", plan_reply, lang=lang, owner_id=owner_id)
                return OrchestratorResponse(
                    text=plan_reply, lang=lang, intent=decision.intent, model=decision.model, tool_used="agent_plan"
                )

        if use_llm_tool_calling and decision.intent == Intent.CHAT and owner_id == "owner":
            llm_tool = self.try_llm_tool_call(text, device_id=device_id, confirmed=confirmed)
            if llm_tool is not None:
                tool_name, reply = llm_tool
                self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
                return OrchestratorResponse(
                    text=reply, lang=lang, intent=Intent.DIRECT_TOOL, model=decision.model, tool_used=tool_name
                )

        messages = self._build_messages(text, session_id, lang, context=context, owner_id=owner_id)
        try:
            reply = self.llm.chat(model=decision.model, messages=messages) or "I am ready, Aditya Sir."
        except LLMConnectionError:
            if self.cloud_llm.is_configured:
                try:
                    reply = self.cloud_llm.chat(messages) or "I am ready, Aditya Sir."
                except LLMConnectionError:
                    reply = f"[{decision.model} | {lang}] Local LLM is offline right now, Aditya Sir."
            else:
                reply = f"[{decision.model} | {lang}] Local LLM is offline right now, Aditya Sir."

        self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
        return OrchestratorResponse(text=reply, lang=lang, intent=decision.intent, model=decision.model)

    def stream_text(
        self,
        text: str,
        session_id: str = "default",
        *,
        owner_id: str = "owner",
        device_id: str = "web-client",
        confirmed: bool = False,
        context: str = "",
    ) -> Iterator[str]:
        """Stream response tokens for Web/SSE clients through the same orchestrator pipeline."""
        lang = detect_language(text)
        decision = self.router.route(text)
        self.memory.save_message(session_id, "user", text, lang=lang, owner_id=owner_id)

        if decision.intent == Intent.EXIT:
            reply = "Goodbye, Aditya Sir. Shutting down."
            self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
            yield reply
            return

        quiz_reply = self._handle_quiz_turn(text, session_id=session_id)
        if quiz_reply is not None:
            self.memory.save_message(session_id, "assistant", quiz_reply, lang=lang, owner_id=owner_id)
            yield quiz_reply
            return

        clip_action = detect_clipboard_action(text)
        if clip_action is not None:
            reply = self._handle_clipboard_helper(text, clip_action, session_id, lang, context)
            self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
            yield reply
            return

        if _ADD_LAST_LIST_TO_TODO_RE.search(text):
            batch_reply = self._add_last_list_to_todos(session_id, owner_id=owner_id)
            if batch_reply is not None:
                self.memory.save_message(session_id, "assistant", batch_reply, lang=lang, owner_id=owner_id)
                yield batch_reply
                return

        if decision.intent != Intent.AGENT_PLAN and is_study_query(text):
            reply = self.study_qa(text, lang=lang)
            self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
            yield reply
            return

        if decision.intent == Intent.DIRECT_TOOL:
            tool_res = self._run_direct_tool(text, device_id=device_id, confirmed=confirmed, owner_id=owner_id)
            if tool_res is not None:
                _, reply = tool_res
                self.memory.save_message(session_id, "assistant", reply, lang=lang, owner_id=owner_id)
                yield reply
                return

        if decision.intent == Intent.AGENT_PLAN and owner_id == "owner":
            plan_reply = self._run_agent_plan(text, decision.model, device_id=device_id, confirmed=confirmed)
            if plan_reply is not None:
                self.memory.save_message(session_id, "assistant", plan_reply, lang=lang, owner_id=owner_id)
                yield plan_reply
                return

        messages = self._build_messages(text, session_id, lang, context=context, owner_id=owner_id)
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
            self.memory.save_message(session_id, "assistant", final, lang=lang, owner_id=owner_id)

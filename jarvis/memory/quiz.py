"""Phase 3: Exam Quiz Mode from JARVIS_DATA_DIR/docs (one Q at a time, score, citations)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from jarvis.memory.rag import LocalRAGv2


@dataclass
class QuizQuestion:
    question: str
    answer_keywords: set[str]
    reference: str
    citation: str


class ExamQuizSession:
    """Stateful exam quiz session grounded strictly in local study notes."""

    def __init__(self, rag: LocalRAGv2):
        self.rag = rag
        self.active: bool = False
        self.score: int = 0
        self.asked: int = 0
        self._questions: list[QuizQuestion] = []
        self._current: QuizQuestion | None = None

    def _build_questions(self, topic: str = "") -> list[QuizQuestion]:
        chunks = self.rag.search(topic or "definition notes concept form", top_k=5)
        questions: list[QuizQuestion] = []
        for chunk in chunks:
            sentences = [s.strip() for s in re.split(r"[.\n]+", chunk.text) if len(s.strip()) >= 20]
            if not sentences:
                continue
            ref = sentences[0]
            words = [w.lower() for w in re.findall(r"[a-zA-Z]{5,}", ref)]
            if not words:
                continue
            key_set = set(words[:4])
            lead = words[0].capitalize()
            questions.append(
                QuizQuestion(
                    question=f"From your notes ({chunk.citation()}): What do you know about '{lead}'?",
                    answer_keywords=key_set,
                    reference=ref,
                    citation=chunk.citation(),
                )
            )
        return questions

    def start(self, topic: str = "") -> str:
        self._questions = self._build_questions(topic)
        if not self._questions:
            self.active = False
            return "No study notes found in JARVIS_DATA_DIR/docs to start a quiz, Aditya Sir."
        self.active = True
        self.score = 0
        self.asked = 0
        return self._next_question()

    def _next_question(self) -> str:
        if not self._questions:
            self.active = False
            self._current = None
            return f"Quiz finished, Aditya Sir! Final score: {self.score}/{self.asked}."
        self._current = self._questions.pop(0)
        self.asked += 1
        return f"Q{self.asked}: {self._current.question} (Say 'stop quiz' to end.)"

    def submit_answer(self, answer: str) -> str:
        if not self.active or self._current is None:
            return "No active quiz right now, Aditya Sir."
        if re.search(r"\b(stop quiz|quit quiz|end quiz|quiz band)\b", answer.lower()):
            return self.stop()

        ans_words = set(re.findall(r"[a-zA-Z]{4,}", answer.lower()))
        hits = ans_words & self._current.answer_keywords
        is_correct = len(hits) >= 1
        if is_correct:
            self.score += 1
            feedback = f"Correct! (+1) Score: {self.score}/{self.asked}. [{self._current.citation}]"
        else:
            feedback = (
                f"Not quite. Reference: {self._current.reference} [{self._current.citation}]. "
                f"Score: {self.score}/{self.asked}."
            )
        nxt = self._next_question()
        return f"{feedback}\n{nxt}"

    def stop(self) -> str:
        self.active = False
        self._current = None
        return f"Quiz stopped, Aditya Sir. Final score: {self.score}/{self.asked}."

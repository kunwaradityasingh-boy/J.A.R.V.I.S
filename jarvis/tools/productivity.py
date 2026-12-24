"""Section 9: Personal Productivity — Tasks, habits, Pomodoro, and daily briefing."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TaskItem:
    id: str
    title: str
    done: bool = False
    due_date: str = ""


@dataclass
class HabitTracker:
    streaks: dict[str, int] = field(default_factory=dict)

    def check_in(self, habit: str) -> int:
        self.streaks[habit] = self.streaks.get(habit, 0) + 1
        return self.streaks[habit]


class ProductivityManager:
    """Manages tasks, to-do lists, habits, and daily briefings."""

    def __init__(self):
        self.tasks: dict[str, TaskItem] = {}
        self.habits = HabitTracker()
        self.focus_mode: bool = False

    def add_task(self, task_id: str, title: str, due_date: str = "") -> TaskItem:
        item = TaskItem(id=task_id, title=title, due_date=due_date)
        self.tasks[task_id] = item
        return item

    def complete_task(self, task_id: str) -> bool:
        if task_id not in self.tasks:
            return False
        self.tasks[task_id].done = True
        return True

    def daily_briefing(self) -> str:
        pending = [t.title for t in self.tasks.values() if not t.done]
        return f"Daily Briefing: {len(pending)} pending tasks." + (
            " Top: " + ", ".join(pending[:3]) if pending else ""
        )

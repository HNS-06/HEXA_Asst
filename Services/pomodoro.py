"""
HEXA OS - Pomodoro Timer
==============================
Focus timer with work/break cycles,
session tracking, and productivity stats.
"""

import asyncio
import time
from typing import Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class PomodoroSession:
    """A pomodoro session."""
    id: int = 0
    started_at: str = ""
    ended_at: str = ""
    duration_minutes: int = 25
    type: str = "work"  # work, short_break, long_break
    completed: bool = False
    task: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id, "started_at": self.started_at, "ended_at": self.ended_at,
            "duration_minutes": self.duration_minutes, "type": self.type,
            "completed": self.completed, "task": self.task,
        }


class PomodoroTimer:
    """Pomodoro focus timer.

    Capabilities:
    - Configurable work/break intervals
    - Session tracking
    - Task association
    - Break reminders
    - Productivity statistics
    - Background monitoring
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self.work_minutes = 25
        self.short_break = 5
        self.long_break = 15
        self.sessions_before_long = 4
        self._sessions: list[PomodoroSession] = []
        self._current_session: Optional[PomodoroSession] = None
        self._timer_task: Optional[asyncio.Task] = None
        self._running = False
        self._paused = False
        self._session_counter = 0
        self._callbacks: list[Callable] = []
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._initialized = True
        logger.info("Pomodoro Timer initialized")

    async def start(self, task: str = "", minutes: Optional[int] = None) -> PomodoroSession:
        """Start a pomodoro session."""
        if self._running:
            return self._current_session or PomodoroSession()

        self._session_counter += 1
        self._current_session = PomodoroSession(
            id=self._session_counter,
            started_at=datetime.now().isoformat(),
            duration_minutes=minutes or self.work_minutes,
            type="work",
            task=task,
        )
        self._running = True
        self._paused = False

        self._timer_task = asyncio.create_task(self._run_timer())
        logger.info(f"Pomodoro started: {self._current_session.duration_minutes}min - {task}")
        return self._current_session

    async def _run_timer(self) -> None:
        """Run the timer countdown."""
        session = self._current_session
        if not session:
            return

        total_seconds = session.duration_minutes * 60
        elapsed = 0

        while self._running and elapsed < total_seconds:
            if not self._paused:
                elapsed += 1
                remaining = total_seconds - elapsed
                # Notify every minute
                if elapsed % 60 == 0:
                    mins_left = remaining // 60
                    await self._notify("tick", {"remaining_minutes": mins_left, "elapsed_minutes": elapsed // 60})
            await asyncio.sleep(1)

        if self._running:
            session.ended_at = datetime.now().isoformat()
            session.completed = True
            self._sessions.append(session)
            self._running = False
            await self._notify("completed", {"session": session.to_dict()})

            # Auto-start break
            sessions_today = sum(1 for s in self._sessions if s.type == "work")
            if sessions_today % self.sessions_before_long == 0:
                await self._notify("break", {"type": "long_break", "minutes": self.long_break})
            else:
                await self._notify("break", {"type": "short_break", "minutes": self.short_break})

    async def stop(self) -> bool:
        if self._timer_task:
            self._running = False
            self._timer_task.cancel()
            try:
                await self._timer_task
            except asyncio.CancelledError:
                pass
            if self._current_session:
                self._current_session.ended_at = datetime.now().isoformat()
                self._sessions.append(self._current_session)
            self._current_session = None
            return True
        return False

    async def pause(self) -> bool:
        if self._running:
            self._paused = True
            return True
        return False

    async def resume(self) -> bool:
        if self._running and self._paused:
            self._paused = False
            return True
        return False

    async def skip(self) -> bool:
        return await self.stop()

    def get_remaining_seconds(self) -> int:
        if not self._running or not self._current_session:
            return 0
        total = self._current_session.duration_minutes * 60
        return max(0, total - self._elapsed_seconds)

    @property
    def _elapsed_seconds(self) -> int:
        if not self._current_session or not self._current_session.started_at:
            return 0
        start = datetime.fromisoformat(self._current_session.started_at)
        return int((datetime.now() - start).total_seconds())

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "running": self._running,
            "paused": self._paused,
            "current_session": self._current_session.to_dict() if self._current_session else None,
            "remaining_seconds": self.get_remaining_seconds(),
            "total_sessions": len(self._sessions),
            "work_minutes": self.work_minutes,
            "short_break": self.short_break,
            "long_break": self.long_break,
        }

    def get_stats(self) -> dict:
        work_sessions = [s for s in self._sessions if s.type == "work"]
        total_work = sum(s.duration_minutes for s in work_sessions)
        return {
            "total_sessions": len(work_sessions),
            "total_work_minutes": total_work,
            "total_work_hours": round(total_work / 60, 1),
            "completed": sum(1 for s in work_sessions if s.completed),
        }

    async def _notify(self, event: str, data: dict) -> None:
        for callback in self._callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event, data)
                else:
                    callback(event, data)
            except Exception:
                pass

    def on_event(self, callback: Callable) -> None:
        self._callbacks.append(callback)

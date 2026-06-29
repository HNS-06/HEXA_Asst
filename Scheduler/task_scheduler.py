"""
HEXA OS - Task Scheduler
==============================
Manages scheduled tasks, reminders, and timed operations.
"""

import asyncio
import json
from typing import Optional, Callable, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class ScheduleType(Enum):
    ONCE = "once"
    DAILY = "daily"
    WEEKLY = "weekly"
    HOURLY = "hourly"
    INTERVAL = "interval"
    CRON = "cron"


@dataclass
class ScheduledTask:
    """A scheduled task or reminder."""
    id: str = ""
    name: str = ""
    description: str = ""
    schedule_type: ScheduleType = ScheduleType.ONCE
    action: str = ""
    parameters: dict = field(default_factory=dict)
    scheduled_time: Optional[datetime] = None
    interval_seconds: int = 3600
    enabled: bool = True
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    run_count: int = 0
    max_runs: Optional[int] = None
    recurring: bool = False
    metadata: dict = field(default_factory=dict)


class TaskScheduler:
    """Manages scheduled tasks, reminders, and periodic operations."""

    def __init__(self, db=None, config=None, core: Any = None) -> None:
        self.db = db
        self.config = config
        self.core = core
        self._tasks: dict[str, ScheduledTask] = {}
        self._running = False
        self._task_counter = 0
        self._loop_task: Optional[asyncio.Task] = None
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the scheduler."""
        if self._initialized:
            return
        self._initialized = True
        logger.info("Task Scheduler initialized")

    async def start(self) -> None:
        """Start the scheduler loop."""
        if self._running:
            return
        self._running = True
        self._loop_task = asyncio.create_task(self._scheduler_loop())
        logger.info("Task Scheduler started")

    async def stop(self) -> None:
        """Stop the scheduler."""
        self._running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        logger.info("Task Scheduler stopped")

    async def _scheduler_loop(self) -> None:
        """Main scheduler loop that checks and runs tasks."""
        while self._running:
            try:
                now = datetime.now()
                for task_id, task in list(self._tasks.items()):
                    if not task.enabled:
                        continue
                    if task.next_run and now >= task.next_run:
                        await self._execute_task(task)
                        self._calculate_next_run(task)
                    elif task.scheduled_time and now >= task.scheduled_time:
                        await self._execute_task(task)
                        if not task.recurring:
                            task.enabled = False
                        else:
                            self._calculate_next_run(task)
                await asyncio.sleep(1)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")
                await asyncio.sleep(5)

    def _calculate_next_run(self, task: ScheduledTask) -> None:
        """Calculate the next run time for a recurring task."""
        now = datetime.now()
        if task.schedule_type == ScheduleType.ONCE:
            task.next_run = None
        elif task.schedule_type == ScheduleType.INTERVAL:
            task.next_run = now + timedelta(seconds=task.interval_seconds)
        elif task.schedule_type == ScheduleType.DAILY:
            task.next_run = now + timedelta(days=1)
            task.next_run = task.next_run.replace(hour=9, minute=0, second=0)
        elif task.schedule_type == ScheduleType.WEEKLY:
            task.next_run = now + timedelta(weeks=1)
        elif task.schedule_type == ScheduleType.HOURLY:
            task.next_run = now + timedelta(hours=1)
        task.last_run = now
        task.run_count += 1

    async def _execute_task(self, task: ScheduledTask) -> None:
        """Execute a scheduled task."""
        logger.info(f"Executing scheduled task: {task.name}")
        try:
            if self.core:
                # Route to appropriate handler
                if task.action == "system_check":
                    result = await self.core.system_status()
                elif task.action == "reminder":
                    result = {"reminder": task.description, "time": datetime.now().isoformat()}
                elif task.action == "automation":
                    result = await self.core.execute_automation(task.parameters)
                else:
                    result = {"action": task.action, "parameters": task.parameters}
            else:
                result = {"status": "executed", "action": task.action}

            logger.info(f"Task completed: {task.name}")
        except Exception as e:
            logger.error(f"Task execution error ({task.name}): {e}")

    async def schedule_task(
        self,
        name: str,
        action: str,
        schedule_type: ScheduleType = ScheduleType.ONCE,
        scheduled_time: Optional[datetime] = None,
        interval_seconds: int = 3600,
        parameters: Optional[dict] = None,
        description: str = "",
        recurring: bool = False,
    ) -> ScheduledTask:
        """Schedule a new task."""
        self._task_counter += 1
        task_id = f"task_{self._task_counter}"

        task = ScheduledTask(
            id=task_id,
            name=name,
            description=description,
            schedule_type=schedule_type,
            action=action,
            parameters=parameters or {},
            scheduled_time=scheduled_time,
            interval_seconds=interval_seconds,
            recurring=recurring,
        )

        if schedule_type != ScheduleType.ONCE and not task.next_run:
            task.next_run = scheduled_time or datetime.now() + timedelta(seconds=interval_seconds)

        self._tasks[task_id] = task
        logger.info(f"Scheduled task: {name} ({schedule_type.value})")
        return task

    async def set_reminder(
        self,
        message: str,
        remind_at: datetime,
        alert_before_minutes: int = 5,
    ) -> ScheduledTask:
        """Set a reminder."""
        return await self.schedule_task(
            name=f"Reminder: {message[:50]}",
            action="reminder",
            schedule_type=ScheduleType.ONCE,
            scheduled_time=remind_at - timedelta(minutes=alert_before_minutes),
            parameters={"message": message, "remind_at": remind_at.isoformat()},
            description=message,
        )

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a scheduled task."""
        if task_id in self._tasks:
            self._tasks[task_id].enabled = False
            logger.info(f"Cancelled task: {task_id}")
            return True
        return False

    async def delete_task(self, task_id: str) -> bool:
        """Delete a scheduled task."""
        if task_id in self._tasks:
            del self._tasks[task_id]
            return True
        return False

    def get_upcoming_tasks(self, hours: int = 24) -> list[dict]:
        """Get tasks scheduled within the next N hours."""
        cutoff = datetime.now() + timedelta(hours=hours)
        return [
            {
                "id": task.id,
                "name": task.name,
                "action": task.action,
                "next_run": task.next_run.isoformat() if task.next_run else None,
                "scheduled_time": task.scheduled_time.isoformat() if task.scheduled_time else None,
            }
            for task in self._tasks.values()
            if task.enabled and (
                (task.next_run and task.next_run <= cutoff) or
                (task.scheduled_time and task.scheduled_time <= cutoff)
            )
        ]

    def get_status(self) -> dict:
        """Get scheduler status."""
        return {
            "total_tasks": len(self._tasks),
            "active_tasks": sum(1 for t in self._tasks.values() if t.enabled),
            "running": self._running,
        }

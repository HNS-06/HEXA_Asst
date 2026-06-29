"""
HEXA OS - Planning Engine
==============================
Decomposes complex intents into executable task plans.
Manages task dependencies, priorities, and orchestration.
"""

import asyncio
import uuid
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class TaskStatus(Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(Enum):
    LOW = 8
    MEDIUM = 5
    HIGH = 2
    CRITICAL = 1


@dataclass
class Task:
    """A single executable task."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    action: str = ""
    parameters: dict = field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.MEDIUM
    result: Any = None
    error: Optional[str] = None
    dependencies: list[str] = field(default_factory=list)
    parent_id: Optional[str] = None
    subtasks: list[str] = field(default_factory=list)
    retry_count: int = 0
    max_retries: int = 3
    timeout_seconds: int = 300
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    requires_permission: bool = False
    permission_granted: bool = False

    @property
    def duration(self) -> Optional[float]:
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None

    @property
    def is_terminal(self) -> bool:
        return self.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "action": self.action,
            "parameters": self.parameters,
            "status": self.status.value,
            "priority": self.priority.value,
            "dependencies": self.dependencies,
            "result": str(self.result)[:500] if self.result else None,
            "error": self.error,
            "duration": self.duration,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class ExecutionPlan:
    """A plan consisting of ordered tasks."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = ""
    description: str = ""
    tasks: list[Task] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: dict = field(default_factory=dict)

    @property
    def progress(self) -> float:
        if not self.tasks:
            return 0.0
        completed = sum(1 for t in self.tasks if t.is_terminal)
        return completed / len(self.tasks)

    @property
    def is_complete(self) -> bool:
        return all(t.is_terminal for t in self.tasks)

    def get_next_tasks(self) -> list[Task]:
        """Get tasks that are ready to execute (all dependencies met)."""
        ready = []
        completed_keys = {t.id for t in self.tasks if t.status == TaskStatus.COMPLETED} | {t.name for t in self.tasks if t.status == TaskStatus.COMPLETED}
        failed_keys = {t.id for t in self.tasks if t.status in (TaskStatus.FAILED, TaskStatus.CANCELLED)} | {t.name for t in self.tasks if t.status in (TaskStatus.FAILED, TaskStatus.CANCELLED)}

        for task in self.tasks:
            if task.status != TaskStatus.PENDING:
                continue
            # Check dependencies
            deps_met = all(d in completed_keys for d in task.dependencies)
            deps_failed = any(d in failed_keys for d in task.dependencies)
            if deps_failed:
                task.status = TaskStatus.CANCELLED
                task.completed_at = datetime.now()
                continue
            if deps_met:
                ready.append(task)

        return sorted(ready, key=lambda t: t.priority.value)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value,
            "progress": self.progress,
            "tasks": [t.to_dict() for t in self.tasks],
            "created_at": self.created_at.isoformat(),
        }


class PlanningEngine:
    """Decomposes user intents into executable task plans.

    Takes an Intent from the ReasoningEngine and creates a structured
    ExecutionPlan with ordered tasks, dependencies, and priorities.
    """

    # Predefined plan templates
    PLAN_TEMPLATES = {
        "launch_app": lambda params: ExecutionPlan(
            name="Launch Application",
            tasks=[
                Task(
                    name="Find Application",
                    action="find_application",
                    parameters={"app_name": params.get("app_name", "")},
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Launch Application",
                    action="launch_application",
                    parameters={"app_name": params.get("app_name", "")},
                    dependencies=["Find Application"],
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Verify Launch",
                    action="verify_application",
                    parameters={"app_name": params.get("app_name", "")},
                    dependencies=["Launch Application"],
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "system_status": lambda params: ExecutionPlan(
            name="System Status Check",
            tasks=[
                Task(
                    name="Check CPU",
                    action="check_cpu",
                    priority=TaskPriority.MEDIUM,
                    timeout_seconds=10,
                ),
                Task(
                    name="Check Memory",
                    action="check_memory",
                    priority=TaskPriority.MEDIUM,
                    timeout_seconds=10,
                ),
                Task(
                    name="Check Disk",
                    action="check_disk",
                    priority=TaskPriority.MEDIUM,
                    timeout_seconds=10,
                ),
                Task(
                    name="Check Battery",
                    action="check_battery",
                    priority=TaskPriority.MEDIUM,
                    timeout_seconds=10,
                ),
                Task(
                    name="Check Network",
                    action="check_network",
                    priority=TaskPriority.MEDIUM,
                    timeout_seconds=10,
                ),
                Task(
                    name="Generate Report",
                    action="generate_status_report",
                    dependencies=["Check CPU", "Check Memory", "Check Disk", "Check Battery", "Check Network"],
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "continue_work": lambda params: ExecutionPlan(
            name="Restore Workspace",
            tasks=[
                Task(
                    name="Retrieve Project Info",
                    action="get_project_context",
                    parameters={"project_path": params.get("project_path", "")},
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Launch IDE",
                    action="launch_application",
                    parameters={"app_name": params.get("ide", "code")},
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Open Project Folder",
                    action="open_folder",
                    parameters={"path": params.get("project_path", "")},
                    dependencies=["Launch IDE"],
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Open Terminal",
                    action="open_terminal",
                    parameters={"working_dir": params.get("project_path", "")},
                    dependencies=["Launch IDE"],
                    priority=TaskPriority.MEDIUM,
                ),
                Task(
                    name="Summarize Progress",
                    action="summarize_progress",
                    dependencies=["Retrieve Project Info"],
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "daily_brief": lambda params: ExecutionPlan(
            name="Daily Briefing",
            tasks=[
                Task(
                    name="Get Calendar Events",
                    action="get_calendar",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
                Task(
                    name="Get Weather",
                    action="get_weather",
                    priority=TaskPriority.LOW,
                    timeout_seconds=15,
                ),
                Task(
                    name="Check System Status",
                    action="check_system_status",
                    priority=TaskPriority.MEDIUM,
                    timeout_seconds=10,
                ),
                Task(
                    name="Review Recent Files",
                    action="get_recent_files",
                    priority=TaskPriority.MEDIUM,
                    timeout_seconds=10,
                ),
                Task(
                    name="Compile Briefing",
                    action="compile_briefing",
                    dependencies=["Get Calendar Events", "Check System Status", "Review Recent Files"],
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "optimize_system": lambda params: ExecutionPlan(
            name="System Optimization",
            tasks=[
                Task(
                    name="Analyze System",
                    action="deep_system_analysis",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=60,
                ),
                Task(
                    name="Identify Issues",
                    action="identify_optimization_targets",
                    dependencies=["Analyze System"],
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Present Recommendations",
                    action="present_recommendations",
                    dependencies=["Identify Issues"],
                    priority=TaskPriority.MEDIUM,
                    requires_permission=False,
                ),
                Task(
                    name="Apply Safe Optimizations",
                    action="apply_optimizations",
                    dependencies=["Present Recommendations"],
                    priority=TaskPriority.HIGH,
                    requires_permission=True,
                ),
            ],
        ),
        "debug_error": lambda params: ExecutionPlan(
            name="Debug Error",
            tasks=[
                Task(
                    name="Capture Error Details",
                    action="capture_error",
                    parameters={"error_text": params.get("error_text", "")},
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Search for Similar Errors",
                    action="search_error_solutions",
                    dependencies=["Capture Error Details"],
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Analyze Code Context",
                    action="analyze_code_context",
                    dependencies=["Capture Error Details"],
                    priority=TaskPriority.MEDIUM,
                ),
                Task(
                    name="Suggest Fixes",
                    action="suggest_fixes",
                    dependencies=["Search for Similar Errors", "Analyze Code Context"],
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "prepare_meeting": lambda params: ExecutionPlan(
            name="Meeting Preparation",
            tasks=[
                Task(
                    name="Get Calendar Entry",
                    action="get_calendar_entry",
                    parameters={"meeting_id": params.get("meeting_id", "")},
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Gather Related Documents",
                    action="find_meeting_documents",
                    dependencies=["Get Calendar Entry"],
                    priority=TaskPriority.HIGH,
                ),
                Task(
                    name="Review Past Notes",
                    action="get_past_meeting_notes",
                    dependencies=["Get Calendar Entry"],
                    priority=TaskPriority.MEDIUM,
                ),
                Task(
                    name="Compile Brief",
                    action="compile_meeting_brief",
                    dependencies=["Gather Related Documents", "Review Past Notes"],
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "scan_network": lambda params: ExecutionPlan(
            name="Network Scan",
            tasks=[
                Task(
                    name="Scan Network Devices",
                    action="scan_network",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=60,
                ),
            ],
        ),
        "scan_wifi": lambda params: ExecutionPlan(
            name="WiFi Scan",
            tasks=[
                Task(
                    name="Scan WiFi Networks",
                    action="scan_wifi",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=20,
                ),
            ],
        ),
        "hotspot_start": lambda params: ExecutionPlan(
            name="Start Hotspot",
            tasks=[
                Task(
                    name="Start Mobile Hotspot",
                    action="start_hotspot",
                    parameters={
                        "ssid": params.get("ssid", "HEXA_Hotspot"),
                        "password": params.get("password"),
                    },
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "hotspot_stop": lambda params: ExecutionPlan(
            name="Stop Hotspot",
            tasks=[
                Task(
                    name="Stop Mobile Hotspot",
                    action="stop_hotspot",
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "github_repos": lambda params: ExecutionPlan(
            name="List GitHub Repos",
            tasks=[
                Task(
                    name="Fetch Repositories",
                    action="github_repos",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "github_search": lambda params: ExecutionPlan(
            name="GitHub Search",
            tasks=[
                Task(
                    name="Search GitHub",
                    action="github_search",
                    parameters={"query": params.get("query", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "launch_app_smart": lambda params: ExecutionPlan(
            name="Launch Application",
            tasks=[
                Task(
                    name="Launch App",
                    action="launch_app_smart",
                    parameters={"app_name": params.get("app_name", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "web_search": lambda params: ExecutionPlan(
            name="Web Search",
            tasks=[
                Task(
                    name="Search the Web",
                    action="web_search",
                    parameters={"query": params.get("query", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "search_files_deep": lambda params: ExecutionPlan(
            name="File Search",
            tasks=[
                Task(
                    name="Search Files",
                    action="search_files",
                    parameters={"query": params.get("query", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "search_recent_files": lambda params: ExecutionPlan(
            name="Recent Files Search",
            tasks=[
                Task(
                    name="Find Recent Files",
                    action="search_recent_files",
                    parameters={"hours": params.get("hours", 24)},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "get_news": lambda params: ExecutionPlan(
            name="Get News",
            tasks=[
                Task(
                    name="Fetch Headlines",
                    action="get_news",
                    parameters={"category": params.get("category", "general")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=20,
                ),
            ],
        ),
        "get_weather": lambda params: ExecutionPlan(
            name="Get Weather",
            tasks=[
                Task(
                    name="Fetch Weather",
                    action="get_weather",
                    parameters={"city": params.get("city", "auto")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "get_forecast": lambda params: ExecutionPlan(
            name="Get Forecast",
            tasks=[
                Task(
                    name="Fetch Forecast",
                    action="get_forecast",
                    parameters={
                        "city": params.get("city", "auto"),
                        "days": params.get("days", 5),
                    },
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "summarize": lambda params: ExecutionPlan(
            name="Summarize Text",
            tasks=[
                Task(
                    name="Generate Summary",
                    action="summarize",
                    parameters={
                        "text": params.get("text", ""),
                        "source_type": params.get("source_type", "text"),
                    },
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "summarize_email": lambda params: ExecutionPlan(
            name="Summarize Email",
            tasks=[
                Task(
                    name="Summarize Email",
                    action="summarize_email",
                    parameters={
                        "subject": params.get("subject", ""),
                        "body": params.get("body", ""),
                        "sender": params.get("sender", ""),
                    },
                    priority=TaskPriority.HIGH,
                    timeout_seconds=20,
                ),
            ],
        ),
        "ai_complete": lambda params: ExecutionPlan(
            name="AI Completion",
            tasks=[
                Task(
                    name="Generate AI Response",
                    action="ai_complete",
                    parameters={
                        "prompt": params.get("prompt", ""),
                        "model": params.get("model"),
                    },
                    priority=TaskPriority.HIGH,
                    timeout_seconds=60,
                ),
            ],
        ),
        "smart_routines": lambda params: ExecutionPlan(
            name="Smart Routines",
            tasks=[
                Task(
                    name="List Routines",
                    action="smart_routines",
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "run_command": lambda params: ExecutionPlan(
            name="Run Terminal Command",
            tasks=[
                Task(
                    name="Execute Command",
                    action="run_terminal",
                    parameters={"command": params.get("command", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "clipboard_copy": lambda params: ExecutionPlan(
            name="Copy to Clipboard",
            tasks=[
                Task(
                    name="Copy Content",
                    action="clipboard_copy",
                    parameters={"content": params.get("content", "")},
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "clipboard_paste": lambda params: ExecutionPlan(
            name="Paste from Clipboard",
            tasks=[
                Task(
                    name="Paste Content",
                    action="clipboard_paste",
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "clipboard_history": lambda params: ExecutionPlan(
            name="Clipboard History",
            tasks=[
                Task(
                    name="Get History",
                    action="clipboard_history",
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "calculate": lambda params: ExecutionPlan(
            name="Calculate",
            tasks=[
                Task(
                    name="Evaluate Expression",
                    action="calculate",
                    parameters={"expression": params.get("expression", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=10,
                ),
            ],
        ),
        "unit_convert": lambda params: ExecutionPlan(
            name="Unit Conversion",
            tasks=[
                Task(
                    name="Convert Units",
                    action="unit_convert",
                    parameters={
                        "value": params.get("value", 0),
                        "from_unit": params.get("from_unit", ""),
                        "to_unit": params.get("to_unit", ""),
                    },
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "take_screenshot": lambda params: ExecutionPlan(
            name="Take Screenshot",
            tasks=[
                Task(
                    name="Capture Screen",
                    action="screenshot",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "screenshot_ocr": lambda params: ExecutionPlan(
            name="Screenshot OCR",
            tasks=[
                Task(
                    name="Capture and OCR",
                    action="screenshot_ocr",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "clean_system": lambda params: ExecutionPlan(
            name="System Cleanup",
            tasks=[
                Task(
                    name="Clean All",
                    action="clean_system",
                    priority=TaskPriority.HIGH,
                    requires_permission=True,
                    timeout_seconds=120,
                ),
            ],
        ),
        "clean_temp": lambda params: ExecutionPlan(
            name="Temp File Cleanup",
            tasks=[
                Task(
                    name="Clean Temp Files",
                    action="clean_temp",
                    priority=TaskPriority.HIGH,
                    requires_permission=True,
                    timeout_seconds=60,
                ),
            ],
        ),
        "disk_usage": lambda params: ExecutionPlan(
            name="Disk Usage",
            tasks=[
                Task(
                    name="Check Disk Usage",
                    action="disk_usage",
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "email_list": lambda params: ExecutionPlan(
            name="List Emails",
            tasks=[
                Task(
                    name="Fetch Emails",
                    action="email_list",
                    parameters={
                        "folder": params.get("folder", "inbox"),
                        "max_results": params.get("max_results", 20),
                        "unread_only": params.get("unread_only", False),
                    },
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "email_send": lambda params: ExecutionPlan(
            name="Send Email",
            tasks=[
                Task(
                    name="Send Email",
                    action="email_send",
                    parameters={
                        "to": params.get("to", ""),
                        "subject": params.get("subject", ""),
                        "body": params.get("body", ""),
                    },
                    priority=TaskPriority.HIGH,
                    requires_permission=True,
                    timeout_seconds=30,
                ),
            ],
        ),
        "calendar_events": lambda params: ExecutionPlan(
            name="Calendar Events",
            tasks=[
                Task(
                    name="Get Events",
                    action="calendar_events",
                    parameters={"days_ahead": params.get("days_ahead", 7)},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "calendar_create": lambda params: ExecutionPlan(
            name="Create Calendar Event",
            tasks=[
                Task(
                    name="Create Event",
                    action="calendar_create",
                    parameters={
                        "title": params.get("title", ""),
                        "start": params.get("start", ""),
                        "end": params.get("end", ""),
                        "description": params.get("description", ""),
                    },
                    priority=TaskPriority.HIGH,
                    requires_permission=True,
                ),
            ],
        ),
        "note_create": lambda params: ExecutionPlan(
            name="Create Note",
            tasks=[
                Task(
                    name="Create Note",
                    action="note_create",
                    parameters={
                        "title": params.get("title", ""),
                        "content": params.get("content", ""),
                        "category": params.get("category", "general"),
                    },
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "note_list": lambda params: ExecutionPlan(
            name="List Notes",
            tasks=[
                Task(
                    name="List Notes",
                    action="note_list",
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "pomodoro_start": lambda params: ExecutionPlan(
            name="Start Pomodoro",
            tasks=[
                Task(
                    name="Start Timer",
                    action="pomodoro_start",
                    parameters={
                        "task": params.get("task", ""),
                        "minutes": params.get("minutes"),
                    },
                    priority=TaskPriority.HIGH,
                ),
            ],
        ),
        "benchmark_run": lambda params: ExecutionPlan(
            name="Run Benchmark",
            tasks=[
                Task(
                    name="Run Full Benchmark",
                    action="benchmark_run",
                    priority=TaskPriority.HIGH,
                    timeout_seconds=120,
                ),
            ],
        ),
        "translate": lambda params: ExecutionPlan(
            name="Translate Text",
            tasks=[
                Task(
                    name="Translate",
                    action="translate",
                    parameters={
                        "text": params.get("text", ""),
                        "target_lang": params.get("target_lang", "en"),
                    },
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "parse_document": lambda params: ExecutionPlan(
            name="Parse Document",
            tasks=[
                Task(
                    name="Parse File",
                    action="parse_document",
                    parameters={"file_path": params.get("file_path", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=30,
                ),
            ],
        ),
        "vault_search": lambda params: ExecutionPlan(
            name="Search Vault",
            tasks=[
                Task(
                    name="Search Passwords",
                    action="vault_search",
                    parameters={"query": params.get("query", "")},
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "vault_generate_password": lambda params: ExecutionPlan(
            name="Generate Password",
            tasks=[
                Task(
                    name="Generate Password",
                    action="vault_generate_password",
                    parameters={"length": params.get("length", 20)},
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
        "stock_price": lambda params: ExecutionPlan(
            name="Stock Price",
            tasks=[
                Task(
                    name="Get Stock Price",
                    action="stock_price",
                    parameters={"symbol": params.get("symbol", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "crypto_price": lambda params: ExecutionPlan(
            name="Crypto Price",
            tasks=[
                Task(
                    name="Get Crypto Price",
                    action="crypto_price",
                    parameters={"symbol": params.get("symbol", "")},
                    priority=TaskPriority.HIGH,
                    timeout_seconds=15,
                ),
            ],
        ),
        "expense_summary": lambda params: ExecutionPlan(
            name="Expense Summary",
            tasks=[
                Task(
                    name="Get Summary",
                    action="expense_summary",
                    priority=TaskPriority.MEDIUM,
                ),
            ],
        ),
    }

    def __init__(self, db=None, config=None, llm_client=None) -> None:
        self.db = db
        self.config = config
        self.llm_client = llm_client
        self.active_plans: dict[str, ExecutionPlan] = {}
        self.completed_plans: list[ExecutionPlan] = []
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the planning engine."""
        self._initialized = True
        logger.info("Planning Engine initialized")

    async def create_plan(
        self,
        intent_type: str,
        parameters: dict,
        custom_tasks: Optional[list[dict]] = None,
    ) -> ExecutionPlan:
        """Create an execution plan from an intent type and parameters."""
        template = self.PLAN_TEMPLATES.get(intent_type)
        if template:
            plan = template(parameters)
        else:
            plan = await self._generate_custom_plan(intent_type, parameters)

        if custom_tasks:
            for task_def in custom_tasks:
                plan.tasks.append(Task(
                    name=task_def.get("name", "Custom Task"),
                    action=task_def.get("action", "custom"),
                    parameters=task_def.get("parameters", {}),
                    priority=TaskPriority(task_def.get("priority", 5)),
                ))

        self.active_plans[plan.id] = plan
        logger.info(f"Created plan: {plan.name} ({len(plan.tasks)} tasks)")
        return plan

    async def _generate_custom_plan(
        self, intent_type: str, parameters: dict
    ) -> ExecutionPlan:
        """Generate a custom plan when no template exists."""
        if self.llm_client:
            prompt = f"""Decompose this user intent into a sequence of executable tasks.
Intent type: "{intent_type}"
Parameters: {parameters}

Available actions in the system:
- launch_application (params: app_name)
- close_application (params: app_name)
- check_cpu, check_memory, check_disk, check_battery, check_network
- get_system_status
- deep_system_analysis
- apply_optimizations
- execute_intent
- respond (params: message)

Respond with a JSON object containing:
{{
  "name": "Plan Name",
  "description": "Plan Description",
  "tasks": [
    {{
      "name": "Task Name",
      "action": "action_name",
      "parameters": {{}},
      "priority": 5, // 1 (critical), 2 (high), 5 (medium), 8 (low)
      "dependencies": [] // list of Task Names this task depends on
    }}
  ]
}}
Only return the JSON. No other text."""
            try:
                response = await self.llm_client.complete(prompt)
                import json
                if "```json" in response:
                    response = response.split("```json")[1].split("```")[0]
                elif "```" in response:
                    response = response.split("```")[1].split("```")[0]
                data = json.loads(response.strip())
                tasks = []
                for t in data.get("tasks", []):
                    p_val = t.get("priority", 5)
                    try:
                        priority = TaskPriority(p_val)
                    except ValueError:
                        priority = TaskPriority.MEDIUM
                    
                    tasks.append(Task(
                        name=t.get("name", "Task"),
                        action=t.get("action", "execute_intent"),
                        parameters=t.get("parameters", {}),
                        priority=priority,
                        dependencies=t.get("dependencies", []),
                    ))
                if tasks:
                    return ExecutionPlan(
                        name=data.get("name", f"Custom Plan: {intent_type}"),
                        description=data.get("description", f"Dynamic plan for {intent_type}"),
                        tasks=tasks
                    )
            except Exception as e:
                logger.warning(f"Failed to generate LLM custom plan, using fallback: {e}")

        # Fallback implementation
        return ExecutionPlan(
            name=f"Custom Plan: {intent_type}",
            description=f"Auto-generated plan for intent: {intent_type}",
            tasks=[
                Task(
                    name=f"Execute: {intent_type}",
                    action="execute_intent",
                    parameters={"intent_type": intent_type, **parameters},
                    priority=TaskPriority.HIGH,
                ),
            ],
        )

    async def execute_plan(
        self, plan: ExecutionPlan, executor_callback=None
    ) -> ExecutionPlan:
        """Execute a plan by processing tasks in dependency order."""
        plan.status = TaskStatus.RUNNING
        plan.started_at = datetime.now()

        logger.info(f"Executing plan: {plan.name}")

        max_iterations = 100
        iteration = 0

        while not plan.is_complete and iteration < max_iterations:
            iteration += 1
            ready_tasks = plan.get_next_tasks()

            if not ready_tasks:
                # Check if we're stuck
                running = [t for t in plan.tasks if t.status == TaskStatus.RUNNING]
                if not running:
                    logger.warning("Plan has no ready tasks and none running - possible deadlock")
                    break
                await asyncio.sleep(0.1)
                continue

            # Execute ready tasks (potentially in parallel)
            coros = []
            for task in ready_tasks:
                if task.requires_permission and not task.permission_granted:
                    task.status = TaskStatus.PENDING
                    continue
                task.status = TaskStatus.RUNNING
                task.started_at = datetime.now()
                coros.append(self._execute_task(task, executor_callback))

            if coros:
                await asyncio.gather(*coros, return_exceptions=True)

        plan.completed_at = datetime.now()
        if plan.is_complete:
            failed = [t for t in plan.tasks if t.status == TaskStatus.FAILED]
            plan.status = TaskStatus.FAILED if failed else TaskStatus.COMPLETED
        else:
            plan.status = TaskStatus.FAILED

        logger.info(f"Plan completed: {plan.name} (status={plan.status.value})")
        return plan

    async def _execute_task(self, task: Task, executor_callback=None) -> None:
        """Execute a single task."""
        try:
            if executor_callback:
                result = await executor_callback(task)
                task.result = result
            else:
                task.result = {"status": "simulated", "action": task.action}
                await asyncio.sleep(0.05)

            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            logger.debug(f"Task completed: {task.name} ({task.duration:.2f}s)")

        except Exception as e:
            task.retry_count += 1
            if task.retry_count < task.max_retries:
                task.status = TaskStatus.PENDING
                task.started_at = None
                logger.warning(f"Task failed (retry {task.retry_count}): {task.name}: {e}")
            else:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                task.completed_at = datetime.now()
                logger.error(f"Task failed permanently: {task.name}: {e}")

    def get_plan(self, plan_id: str) -> Optional[ExecutionPlan]:
        """Get an active plan by ID."""
        return self.active_plans.get(plan_id)

    def cancel_plan(self, plan_id: str) -> bool:
        """Cancel an active plan."""
        plan = self.active_plans.get(plan_id)
        if plan:
            plan.status = TaskStatus.CANCELLED
            for task in plan.tasks:
                if not task.is_terminal:
                    task.status = TaskStatus.CANCELLED
            return True
        return False

    def get_stats(self) -> dict:
        """Get planning engine statistics."""
        return {
            "active_plans": len(self.active_plans),
            "completed_plans": len(self.completed_plans),
            "total_tasks": sum(len(p.tasks) for p in self.active_plans.values()),
        }

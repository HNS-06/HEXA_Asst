"""
HEXA OS - Agent System
==========================
Specialized AI agents for different domains.
Each agent handles a specific type of task and communicates
through the central PlanningEngine.
"""

import asyncio
import json
from typing import Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class AgentType(Enum):
    CODING = "coding"
    RESEARCH = "research"
    SECURITY = "security"
    AUTOMATION = "automation"
    FINANCE = "finance"
    CREATIVE = "creative"
    LEARNING = "learning"
    HARDWARE = "hardware"
    DEVELOPER = "developer"
    SYSTEM = "system"
    PLANNER = "planner"
    EMAIL = "email"
    MEETING = "meeting"


class AgentStatus(Enum):
    IDLE = "idle"
    ACTIVE = "active"
    BLOCKED = "blocked"
    ERROR = "error"
    OFFLINE = "offline"


@dataclass
class AgentMessage:
    """Message between agents."""
    sender: str
    receiver: str
    content: Any
    message_type: str = "request"
    correlation_id: str = ""
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class AgentCapability:
    """Describes what an agent can do."""
    name: str
    description: str
    input_types: list[str] = field(default_factory=list)
    output_types: list[str] = field(default_factory=list)


@dataclass
class AgentState:
    """Current state of an agent."""
    agent_id: str
    agent_type: AgentType
    status: AgentStatus = AgentStatus.IDLE
    current_task: Optional[str] = None
    tasks_completed: int = 0
    errors: int = 0
    last_active: Optional[datetime] = None
    capabilities: list[AgentCapability] = field(default_factory=list)
    config: dict = field(default_factory=dict)


class BaseAgent:
    """Base class for all HEXA agents."""

    AGENT_TYPE = AgentType.SYSTEM
    CAPABILITIES: list[AgentCapability] = []

    def __init__(
        self,
        agent_id: str,
        llm_client=None,
        memory_engine=None,
        context_engine=None,
        automation_engine=None,
    ) -> None:
        self.agent_id = agent_id
        self.llm_client = llm_client
        self.memory = memory_engine
        self.context = context_engine
        self.automation = automation_engine
        self.state = AgentState(
            agent_id=agent_id,
            agent_type=self.AGENT_TYPE,
            capabilities=self.CAPABILITIES,
        )
        self._message_handlers: dict[str, Callable] = {}
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the agent."""
        self._initialized = True
        self.state.status = AgentStatus.IDLE
        logger.info(f"Agent initialized: {self.agent_id} ({self.AGENT_TYPE.value})")

    async def process(self, task: dict) -> dict:
        """Process a task and return results. Override in subclasses."""
        raise NotImplementedError

    async def handle_message(self, message: AgentMessage) -> Optional[AgentMessage]:
        """Handle an incoming message from another agent."""
        return None

    def get_status(self) -> dict:
        """Get agent status."""
        return {
            "id": self.agent_id,
            "type": self.AGENT_TYPE.value,
            "status": self.state.status.value,
            "current_task": self.state.current_task,
            "tasks_completed": self.state.tasks_completed,
            "errors": self.state.errors,
            "capabilities": [c.name for c in self.CAPABILITIES],
        }


class CodingAgent(BaseAgent):
    """Handles code generation, explanation, and review tasks."""
    AGENT_TYPE = AgentType.CODING
    CAPABILITIES = [
        AgentCapability("generate_code", "Generate code from description", ["text"], ["code"]),
        AgentCapability("explain_code", "Explain code functionality", ["code"], ["text"]),
        AgentCapability("review_code", "Review code for issues", ["code"], ["report"]),
        AgentCapability("refactor_code", "Suggest code improvements", ["code"], ["code"]),
    ]

    async def process(self, task: dict) -> dict:
        self.state.status = AgentStatus.ACTIVE
        self.state.current_task = task.get("name", "coding_task")

        try:
            task_type = task.get("type", "generate")
            description = task.get("description", "")
            code = task.get("code", "")
            language = task.get("language", "python")

            if task_type == "generate":
                result = await self._generate_code(description, language)
            elif task_type == "explain":
                result = await self._explain_code(code)
            elif task_type == "review":
                result = await self._review_code(code, language)
            elif task_type == "refactor":
                result = await self._refactor_code(code, language)
            else:
                result = {"error": f"Unknown task type: {task_type}"}

            self.state.tasks_completed += 1
            self.state.status = AgentStatus.IDLE
            self.state.last_active = datetime.now()
            return result

        except Exception as e:
            self.state.errors += 1
            self.state.status = AgentStatus.ERROR
            logger.error(f"Coding agent error: {e}")
            return {"error": str(e)}
        finally:
            self.state.current_task = None

    async def _generate_code(self, description: str, language: str) -> dict:
        """Generate code from a description."""
        if self.llm_client:
            prompt = f"Generate {language} code for: {description}\n\nProvide clean, production-ready code with comments."
            code = await self.llm_client.complete(prompt)
            return {"code": code, "language": language}
        return {"code": f"# Generated for: {description}\n# LLM client not available", "language": language}

    async def _explain_code(self, code: str) -> dict:
        """Explain code functionality."""
        if self.llm_client:
            prompt = f"Explain this code in detail:\n\n{code}"
            explanation = await self.llm_client.complete(prompt)
            return {"explanation": explanation}
        return {"explanation": "LLM client not available for code explanation."}

    async def _review_code(self, code: str, language: str) -> dict:
        """Review code for issues."""
        issues = []
        suggestions = []

        # Static analysis basics
        lines = code.split("\n")
        for i, line in enumerate(lines, 1):
            if len(line) > 120:
                issues.append({"line": i, "type": "style", "message": "Line exceeds 120 characters"})
            if "TODO" in line or "FIXME" in line:
                issues.append({"line": i, "type": "todo", "message": "Unresolved TODO/FIXME"})
            if "eval(" in line or "exec(" in line:
                issues.append({"line": i, "type": "security", "message": "Use of eval/exec detected"})

        if self.llm_client:
            prompt = f"Review this {language} code for bugs, performance issues, and improvements:\n\n{code}"
            llm_review = await self.llm_client.complete(prompt)
            return {"issues": issues, "suggestions": [llm_review]}

        return {"issues": issues, "suggestions": suggestions}

    async def _refactor_code(self, code: str, language: str) -> dict:
        """Suggest code refactoring."""
        if self.llm_client:
            prompt = f"Refactor this {language} code for better readability, performance, and maintainability:\n\n{code}"
            refactored = await self.llm_client.complete(prompt)
            return {"refactored_code": refactored}
        return {"refactored_code": code}


class SystemAgent(BaseAgent):
    """Handles system monitoring, optimization, and diagnostics."""
    AGENT_TYPE = AgentType.SYSTEM
    CAPABILITIES = [
        AgentCapability("system_status", "Get system health status", [], ["report"]),
        AgentCapability("optimize", "Optimize system performance", ["parameters"], ["result"]),
        AgentCapability("diagnose", "Run hardware diagnostics", [], ["report"]),
    ]

    async def process(self, task: dict) -> dict:
        self.state.status = AgentStatus.ACTIVE
        self.state.current_task = task.get("name", "system_task")

        try:
            task_type = task.get("type", "status")

            if task_type == "status":
                result = await self._get_status()
            elif task_type == "optimize":
                result = await self._optimize_system(task.get("focus", "all"))
            elif task_type == "diagnose":
                result = await self._diagnose()
            else:
                result = {"error": f"Unknown task type: {task_type}"}

            self.state.tasks_completed += 1
            self.state.status = AgentStatus.IDLE
            self.state.last_active = datetime.now()
            return result

        except Exception as e:
            self.state.errors += 1
            self.state.status = AgentStatus.ERROR
            return {"error": str(e)}
        finally:
            self.state.current_task = None

    async def _get_status(self) -> dict:
        """Get comprehensive system status."""
        try:
            import psutil

            status = {
                "cpu_percent": psutil.cpu_percent(interval=1),
                "cpu_count": psutil.cpu_count(),
                "ram": {
                    "total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
                    "used_gb": round(psutil.virtual_memory().used / (1024**3), 2),
                    "percent": psutil.virtual_memory().percent,
                },
                "disk": {
                    "total_gb": round(psutil.disk_usage("/").total / (1024**3), 2),
                    "used_gb": round(psutil.disk_usage("/").used / (1024**3), 2),
                    "percent": psutil.disk_usage("/").percent,
                },
                "boot_time": datetime.fromtimestamp(psutil.boot_time()).isoformat(),
                "uptime_hours": round((datetime.now().timestamp() - psutil.boot_time()) / 3600, 1),
            }

            battery = psutil.sensors_battery()
            if battery:
                status["battery"] = {
                    "percent": battery.percent,
                    "charging": battery.power_plugged,
                }

            return status

        except Exception as e:
            return {"error": str(e)}

    async def _optimize_system(self, focus: str) -> dict:
        """Suggest and apply system optimizations."""
        recommendations = []

        try:
            import psutil

            # Check startup programs
            cpu = psutil.cpu_percent(interval=0.1)
            ram = psutil.virtual_memory().percent

            if cpu > 80:
                recommendations.append({
                    "area": "cpu",
                    "action": "Consider closing heavy background processes",
                    "severity": "high",
                })

            if ram > 80:
                recommendations.append({
                    "area": "memory",
                    "action": "Memory usage is high. Consider closing unused applications.",
                    "severity": "high",
                })

            # Disk cleanup suggestion
            disk = psutil.disk_usage("/").percent
            if disk > 85:
                recommendations.append({
                    "area": "disk",
                    "action": "Run disk cleanup to free space",
                    "severity": "medium",
                })

            return {
                "optimizations": recommendations,
                "current_state": {
                    "cpu": cpu,
                    "ram": ram,
                    "disk": disk,
                },
            }

        except Exception as e:
            return {"error": str(e)}

    async def _diagnose(self) -> dict:
        """Run hardware diagnostics."""
        diagnostics = {
            "timestamp": datetime.now().isoformat(),
            "checks": [],
        }

        try:
            import psutil

            # CPU check
            cpu = psutil.cpu_percent(interval=1)
            diagnostics["checks"].append({
                "component": "CPU",
                "status": "warning" if cpu > 80 else "ok",
                "value": f"{cpu}%",
            })

            # Memory check
            ram = psutil.virtual_memory()
            diagnostics["checks"].append({
                "component": "RAM",
                "status": "warning" if ram.percent > 80 else "ok",
                "value": f"{ram.percent}% ({ram.used / (1024**3):.1f}GB / {ram.total / (1024**3):.1f}GB)",
            })

            # Disk check
            disk = psutil.disk_usage("/")
            diagnostics["checks"].append({
                "component": "Disk",
                "status": "critical" if disk.percent > 90 else "warning" if disk.percent > 80 else "ok",
                "value": f"{disk.percent}% used",
            })

        except Exception as e:
            diagnostics["error"] = str(e)

        return diagnostics


class EmailAgent(BaseAgent):
    """Handles email drafting and management."""
    AGENT_TYPE = AgentType.EMAIL
    CAPABILITIES = [
        AgentCapability("draft_email", "Draft an email", ["parameters"], ["draft"]),
        AgentCapability("summarize_emails", "Summarize recent emails", [], ["summary"]),
    ]

    async def process(self, task: dict) -> dict:
        self.state.status = AgentStatus.ACTIVE
        try:
            if task.get("type") == "draft":
                return await self._draft_email(task)
            elif task.get("type") == "summarize":
                return await self._summarize_emails()
            return {"error": "Unknown email task"}
        except Exception as e:
            self.state.errors += 1
            return {"error": str(e)}
        finally:
            self.state.status = AgentStatus.IDLE
            self.state.current_task = None

    async def _draft_email(self, task: dict) -> dict:
        """Draft an email based on parameters."""
        recipient = task.get("recipient", "")
        subject = task.get("subject", "")
        context = task.get("context", "")
        tone = task.get("tone", "professional")

        if self.llm_client:
            prompt = f"""Draft a {tone} email to {recipient}.
Subject: {subject}
Context: {context}

Write a well-structured email."""
            draft = await self.llm_client.complete(prompt)
            return {"draft": draft, "recipient": recipient, "subject": subject}

        return {"draft": f"Dear {recipient},\n\n{context}\n\nBest regards", "recipient": recipient}

    async def _summarize_emails(self) -> dict:
        """Summarize recent emails."""
        return {"summary": "Email integration not yet connected."}


class MeetingAgent(BaseAgent):
    """Handles meeting preparation and summaries."""
    AGENT_TYPE = AgentType.MEETING
    CAPABILITIES = [
        AgentCapability("prepare_meeting", "Prepare for a meeting", ["parameters"], ["brief"]),
        AgentCapability("summarize_meeting", "Summarize meeting notes", ["text"], ["summary"]),
    ]

    async def process(self, task: dict) -> dict:
        self.state.status = AgentStatus.ACTIVE
        try:
            if task.get("type") == "prepare":
                return await self._prepare_meeting(task)
            elif task.get("type") == "summarize":
                return await self._summarize_meeting(task)
            return {"error": "Unknown meeting task"}
        except Exception as e:
            self.state.errors += 1
            return {"error": str(e)}
        finally:
            self.state.status = AgentStatus.IDLE

    async def _prepare_meeting(self, task: dict) -> dict:
        """Prepare a meeting brief."""
        meeting_name = task.get("name", "Meeting")
        return {
            "brief": f"Preparation for: {meeting_name}",
            "suggestions": [
                "Review previous meeting notes",
                "Prepare agenda items",
                "Check participant availability",
                "Gather relevant documents",
            ],
        }

    async def _summarize_meeting(self, task: dict) -> dict:
        """Summarize meeting notes."""
        notes = task.get("notes", "")
        if self.llm_client and notes:
            prompt = f"Summarize these meeting notes with key points and action items:\n\n{notes}"
            summary = await self.llm_client.complete(prompt)
            return {"summary": summary}
        return {"summary": "No meeting notes provided."}


class AgentRegistry:
    """Central registry and coordinator for all agents."""

    AGENT_CLASSES = {
        AgentType.CODING: CodingAgent,
        AgentType.SYSTEM: SystemAgent,
        AgentType.EMAIL: EmailAgent,
        AgentType.MEETING: MeetingAgent,
    }

    def __init__(self, llm_client=None, memory_engine=None, context_engine=None, automation_engine=None) -> None:
        self.llm_client = llm_client
        self.memory = memory_engine
        self.context = context_engine
        self.automation = automation_engine
        self.agents: dict[str, BaseAgent] = {}
        self._message_queue: asyncio.Queue = asyncio.Queue()
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the agent registry and default agents."""
        if self._initialized:
            return

        for agent_type, agent_class in self.AGENT_CLASSES.items():
            agent_id = f"{agent_type.value}_agent"
            agent = agent_class(
                agent_id=agent_id,
                llm_client=self.llm_client,
                memory_engine=self.memory,
                context_engine=self.context,
                automation_engine=self.automation,
            )
            await agent.initialize()
            self.agents[agent_id] = agent

        self._initialized = True
        logger.info(f"Agent registry initialized with {len(self.agents)} agents")

    async def get_agent(self, agent_type: AgentType) -> Optional[BaseAgent]:
        """Get an agent by type."""
        agent_id = f"{agent_type.value}_agent"
        return self.agents.get(agent_id)

    async def dispatch_task(
        self,
        agent_type: AgentType,
        task: dict,
    ) -> dict:
        """Dispatch a task to a specific agent."""
        agent = await self.get_agent(agent_type)
        if not agent:
            return {"error": f"Agent not found: {agent_type.value}"}

        return await agent.process(task)

    async def send_message(self, message: AgentMessage) -> Optional[AgentMessage]:
        """Send a message between agents."""
        receiver = self.agents.get(message.receiver)
        if receiver:
            return await receiver.handle_message(message)
        return None

    def get_all_statuses(self) -> dict:
        """Get status of all agents."""
        return {agent_id: agent.get_status() for agent_id, agent in self.agents.items()}

    def get_available_agents(self) -> list[str]:
        """Get list of available agent types."""
        return [agent.AGENT_TYPE.value for agent in self.agents.values()]

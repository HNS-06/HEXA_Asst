"""
HEXA OS - Test Suite
========================
Comprehensive tests for all HEXA OS components.
"""

import asyncio
import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestConfigManager:
    """Tests for the configuration manager."""

    def test_default_config(self):
        from AI_Core.config_manager import HEXAConfig
        config = HEXAConfig()
        assert config.system.name == "HEXA OS"
        assert config.system.version == "1.0.0"
        assert config.ai.default_model == "llama3.1"
        assert config.voice.wake_word == "HEXA"

    def test_config_singleton(self):
        from AI_Core.config_manager import HEXAConfig
        c1 = HEXAConfig()
        c2 = HEXAConfig()
        assert c1 is c2

    def test_get_set(self):
        from AI_Core.config_manager import HEXAConfig
        config = HEXAConfig()
        config.set("ai", "temperature", 0.8)
        assert config.get("ai", "temperature") == 0.8

    def test_to_dict(self):
        from AI_Core.config_manager import HEXAConfig
        config = HEXAConfig()
        d = config.to_dict()
        assert "system" in d
        assert "ai" in d
        assert "voice" in d


class TestMemoryEngine:
    """Tests for the memory engine."""

    @pytest.fixture
    def memory(self):
        from AI_Core.Memory.memory_engine import MemoryEngine
        return MemoryEngine()

    def test_session_management(self, memory):
        memory.start_session("test_session")
        assert "test_session" in memory.conversations

    def test_add_conversation_turn(self, memory):
        memory.start_session("test")
        turn = memory.add_conversation_turn(
            "test", "user", "Hello HEXA"
        )
        assert turn.role == "user"
        assert turn.content == "Hello HEXA"
        assert len(memory.conversations["test"]) == 1

    def test_conversation_context(self, memory):
        memory.start_session("test")
        for i in range(5):
            memory.add_conversation_turn("test", "user", f"Message {i}")
        context = memory.get_conversation_context("test", max_turns=3)
        assert len(context) == 3
        assert context[0].content == "Message 2"


class TestReasoningEngine:
    """Tests for the reasoning engine."""

    @pytest.fixture
    def reasoning(self):
        from AI_Core.Reasoning.reasoning_engine import ReasoningEngine
        return ReasoningEngine()

    @pytest.mark.asyncio
    async def test_launch_app_detection(self, reasoning):
        from AI_Core.Reasoning.reasoning_engine import IntentType
        intent = await reasoning.process("Open Chrome")
        assert intent.type == IntentType.LAUNCH_APP

    @pytest.mark.asyncio
    async def test_close_app_detection(self, reasoning):
        from AI_Core.Reasoning.reasoning_engine import IntentType
        intent = await reasoning.process("Close Firefox")
        assert intent.type == IntentType.CLOSE_APP

    @pytest.mark.asyncio
    async def test_query_detection(self, reasoning):
        from AI_Core.Reasoning.reasoning_engine import IntentType
        intent = await reasoning.process("What is the weather today?")
        assert intent.type in (IntentType.QUERY, IntentType.CONVERSATION)

    @pytest.mark.asyncio
    async def test_system_status_detection(self, reasoning):
        from AI_Core.Reasoning.reasoning_engine import IntentType
        intent = await reasoning.process("What's my system status?")
        assert intent.type == IntentType.SYSTEM_STATUS

    @pytest.mark.asyncio
    async def test_code_generate_detection(self, reasoning):
        from AI_Core.Reasoning.reasoning_engine import IntentType
        intent = await reasoning.process("Write a Python function to sort a list")
        assert intent.type == IntentType.CODE_GENERATE

    @pytest.mark.asyncio
    async def test_entity_extraction(self, reasoning):
        intent = await reasoning.process("Open Visual Studio Code")
        assert "app_name" in intent.entities


class TestPlanningEngine:
    """Tests for the planning engine."""

    @pytest.fixture
    def planning(self):
        from AI_Core.Planning.planning_engine import PlanningEngine
        return PlanningEngine()

    @pytest.mark.asyncio
    async def test_create_plan(self, planning):
        from AI_Core.Planning.planning_engine import TaskStatus
        plan = await planning.create_plan(
            "launch_app",
            {"app_name": "chrome"}
        )
        assert plan.name == "Launch Application"
        assert len(plan.tasks) > 0

    @pytest.mark.asyncio
    async def test_execute_plan(self, planning):
        from AI_Core.Planning.planning_engine import TaskStatus
        plan = await planning.create_plan(
            "launch_app",
            {"app_name": "chrome"}
        )
        plan = await planning.execute_plan(plan)
        assert plan.status in (TaskStatus.COMPLETED, TaskStatus.FAILED)


class TestSecurityManager:
    """Tests for the security manager."""

    @pytest.fixture
    def security(self):
        from Security.security_manager import SecurityManager
        return SecurityManager()

    def test_encrypt_decrypt(self, security):
        original = "Hello, HEXA!"
        encrypted = security.encrypt(original)
        decrypted = security.decrypt(encrypted)
        assert decrypted == original

    def test_hash(self, security):
        h1 = security.hash_data("test")
        h2 = security.hash_data("test")
        assert h1 == h2
        assert len(h1) == 64  # SHA-256 hex digest

    def test_permissions(self, security):
        from Security.security_manager import PermissionLevel
        security.grant_permission("test_resource", PermissionLevel.READ, "test_user")
        assert security.check_permission("test_resource", PermissionLevel.READ, "test_user")
        assert not security.check_permission("test_resource", PermissionLevel.WRITE, "test_user")

    def test_audit_log(self, security):
        security.audit_event(
            "test_event",
            source="test",
            action="test_action",
        )
        log = security.get_audit_log()
        assert len(log) > 0


class TestKnowledgeGraph:
    """Tests for the knowledge graph."""

    @pytest.fixture
    def kg(self):
        from AI_Core.Knowledge.knowledge_graph import KnowledgeGraph
        return KnowledgeGraph()

    @pytest.mark.asyncio
    async def test_add_node(self, kg):
        node = await kg.add_node("Python", "technology")
        assert node.label == "Python"
        assert node.node_type == "technology"

    @pytest.mark.asyncio
    async def test_add_edge(self, kg):
        node_a = await kg.add_node("HEXA", "project")
        node_b = await kg.add_node("Python", "technology")
        edge = await kg.add_edge(node_a.id, node_b.id, "uses")
        assert edge.source_id == node_a.id
        assert edge.target_id == node_b.id


class TestNotificationCenter:
    """Tests for the notification center."""

    @pytest.fixture
    def nc(self):
        from UI.notification_center import NotificationCenter
        return NotificationCenter()

    @pytest.mark.asyncio
    async def test_notify(self, nc):
        from UI.notification_center import NotificationSeverity
        notif = await nc.notify(
            "Test",
            "Test notification",
            NotificationSeverity.INFO,
        )
        assert notif.title == "Test"

    @pytest.mark.asyncio
    async def test_unread(self, nc):
        from UI.notification_center import NotificationSeverity
        await nc.notify("Title 1", "Message 1", NotificationSeverity.INFO)
        await nc.notify("Title 2", "Message 2", NotificationSeverity.WARNING)
        unread = nc.get_unread()
        assert len(unread) == 2

    @pytest.mark.asyncio
    async def test_mark_read(self, nc):
        from UI.notification_center import NotificationSeverity
        notif = await nc.notify("Title", "Message", NotificationSeverity.INFO)
        nc.mark_read(notif.id)
        assert len(nc.get_unread()) == 0


class TestSystemMonitor:
    """Tests for the system monitor."""

    @pytest.fixture
    def monitor(self):
        from Services.system_monitor import SystemMonitor
        return SystemMonitor()

    @pytest.mark.asyncio
    async def test_collect_metrics(self, monitor):
        await monitor._collect_metrics()
        assert monitor.metrics.cpu_percent >= 0
        assert monitor.metrics.ram_percent > 0
        assert monitor.metrics.ram_total_gb > 0


class TestAutomationEngine:
    """Tests for the automation engine."""

    @pytest.fixture
    def automation(self):
        from Automation.automation_engine import AutomationEngine
        return AutomationEngine()

    @pytest.mark.asyncio
    async def test_search_files(self, automation):
        result = await automation.search_files("config", max_results=5)
        assert result.success

    @pytest.mark.asyncio
    async def test_create_rule(self, automation):
        rule = await automation.create_rule(
            "Test Rule",
            "event",
            {"event": "test_event"},
            [{"type": "notification", "message": "Test triggered"}],
        )
        assert rule.name == "Test Rule"


class TestTaskScheduler:
    """Tests for the task scheduler."""

    @pytest.fixture
    def scheduler(self):
        from Scheduler.task_scheduler import TaskScheduler
        return TaskScheduler()

    @pytest.mark.asyncio
    async def test_schedule_task(self, scheduler):
        from Scheduler.task_scheduler import ScheduleType
        task = await scheduler.schedule_task(
            "Test Task",
            "test_action",
            ScheduleType.ONCE,
        )
        assert task.name == "Test Task"

    @pytest.mark.asyncio
    async def test_set_reminder(self, scheduler):
        from datetime import datetime, timedelta
        remind_at = datetime.now() + timedelta(hours=1)
        task = await scheduler.set_reminder("Test reminder", remind_at)
        assert "Test reminder" in task.name

    def test_get_status(self, scheduler):
        status = scheduler.get_status()
        assert "total_tasks" in status


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

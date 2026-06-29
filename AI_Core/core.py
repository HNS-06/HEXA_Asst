"""
HEXA OS - AI Core Orchestrator
===================================
The central nervous system of HEXA OS.
Manages all engines, coordinates services, processes user input,
and orchestrates the entire system lifecycle.
"""

import asyncio
import inspect
import uuid
import json
from pathlib import Path
from typing import Optional, Any, Callable
from datetime import datetime
from loguru import logger


class HEXACore:
    """Central orchestrator for HEXA OS.

    Coordinates all engines and services:
    - Memory Engine (persistent memory)
    - Context Engine (system awareness)
    - Reasoning Engine (intent detection)
    - Planning Engine (task decomposition)
    - Voice Engine (speech I/O)
    - Vision Engine (screen understanding)
    - Automation Engine (system control)
    - Agent System (specialized agents)
    - Knowledge Graph (relationships)
    - Security Manager (protection)
    - System Monitor (resources)
    - Plugin Manager (extensibility)
    - Task Scheduler (automation)
    - Developer Engine (coding assist)
    - Notification Center (alerts)
    """

    def __init__(self, config=None) -> None:
        self.config = config
        self._initialized = False
        self._running = False
        self.llm_client = None

        # Engines (initialized in start())
        self.memory_engine = None
        self.context_engine = None
        self.reasoning_engine = None
        self.planning_engine = None
        self.voice_engine = None
        self.vision_engine = None
        self.automation_engine = None
        self.agent_registry = None
        self.knowledge_graph = None
        self.security_manager = None
        self.system_monitor = None
        self.plugin_manager = None
        self.task_scheduler = None
        self.developer_engine = None
        self.notification_center = None

        # New engines
        self.network_scanner = None
        self.wifi_scanner = None
        self.hotspot_manager = None
        self.github = None
        self.app_launcher = None
        self.web_search = None
        self.file_search = None
        self.news_engine = None
        self.weather_engine = None
        self.summarizer = None
        self.ai_hub = None
        self.smart_auto = None

        # Third batch engines
        self.terminal = None
        self.clipboard = None
        self.calculator = None
        self.screenshot_engine = None
        self.system_cleaner = None
        self.email = None
        self.calendar = None
        self.notes = None
        self.pomodoro = None
        self.benchmark = None
        self.translator = None
        self.doc_parser = None
        self.vault = None
        self.finance = None

        # Database
        self.db = None

        # Session
        self.session_id = str(uuid.uuid4())[:8]
        self._custom_commands: dict[str, Callable] = {}
        self._custom_intents: dict[str, Callable] = {}
        self._event_handlers: dict[str, list[Callable]] = {}

    async def initialize(self) -> None:
        """Initialize all engines and services."""
        if self._initialized:
            return

        logger.info("=" * 60)
        logger.info("  HEXA OS - Initializing")
        logger.info("=" * 60)

        # Load configuration
        if self.config:
            from AI_Core.config_manager import config as default_config
            if not self.config._loaded:
                self.config.load()

        # Initialize database
        from Database.schema import HEXADatabase
        db_path = self.config.system.database_path if self.config else "Database/HEXA.db"
        # Make the database path absolute relative to project root if it is relative
        db_path_obj = Path(db_path)
        if not db_path_obj.is_absolute():
            # Resolve relative to the project root directory
            db_path = str(Path(__file__).parent.parent.absolute() / db_path_obj)
        self.db = HEXADatabase(db_path)
        self.db.connect()
        self.db.initialize()

        # Initialize all engines
        await self._init_engines()

        # Start background services
        await self._start_services()

        self._initialized = True
        logger.info("=" * 60)
        logger.info("  HEXA OS - Ready")
        logger.info("=" * 60)

    async def _init_engines(self) -> None:
        """Initialize all engines in dependency order."""
        from AI_Core.Memory.memory_engine import MemoryEngine
        from AI_Core.Context.context_engine import ContextEngine
        from AI_Core.Reasoning.reasoning_engine import ReasoningEngine
        from AI_Core.Planning.planning_engine import PlanningEngine
        from Voice.voice_engine import VoiceEngine
        from Vision.vision_engine import VisionEngine
        from Automation.automation_engine import AutomationEngine
        from Automation.developer_engine import DeveloperEngine
        from AI_Core.Agents.agent_system import AgentRegistry
        from AI_Core.Knowledge.knowledge_graph import KnowledgeGraph
        from Security.security_manager import SecurityManager
        from Services.system_monitor import SystemMonitor
        from Plugins.plugin_manager import PluginManager
        from Scheduler.task_scheduler import TaskScheduler
        from UI.notification_center import NotificationCenter

        # Phase 0: LLM client initialization (Primary Brain)
        logger.info("Initializing LLM Client...")
        from AI_Core.llm_client import LLMClientFactory
        self.llm_client = LLMClientFactory.get_client(config=self.config)

        # Phase 1: Core infrastructure
        logger.info("Initializing Security Manager...")
        self.security_manager = SecurityManager(db=self.db, config=self.config)
        await self.security_manager.initialize()

        logger.info("Initializing Notification Center...")
        self.notification_center = NotificationCenter(db=self.db, config=self.config)
        await self.notification_center.initialize()

        logger.info("Initializing Memory Engine...")
        self.memory_engine = MemoryEngine(db=self.db, config=self.config)
        await self.memory_engine.initialize()

        logger.info("Initializing Context Engine...")
        self.context_engine = ContextEngine(db=self.db, config=self.config)
        await self.context_engine.initialize()

        # Phase 2: Intelligence engines
        logger.info("Initializing Knowledge Graph...")
        self.knowledge_graph = KnowledgeGraph(db=self.db, config=self.config)
        await self.knowledge_graph.initialize()

        logger.info("Initializing Reasoning Engine...")
        self.reasoning_engine = ReasoningEngine(
            llm_client=self.llm_client,
            memory_engine=self.memory_engine,
            context_engine=self.context_engine,
        )
        await self.reasoning_engine.initialize()

        logger.info("Initializing Planning Engine...")
        self.planning_engine = PlanningEngine(db=self.db, config=self.config, llm_client=self.llm_client)
        await self.planning_engine.initialize()

        # Phase 3: Interface engines
        logger.info("Initializing Voice Engine...")
        self.voice_engine = VoiceEngine(config=self.config)
        await self.voice_engine.initialize()

        logger.info("Initializing Vision Engine...")
        self.vision_engine = VisionEngine(db=self.db, config=self.config)
        await self.vision_engine.initialize()

        # Phase 4: Action engines
        logger.info("Initializing Automation Engine...")
        self.automation_engine = AutomationEngine(db=self.db, config=self.config)
        await self.automation_engine.initialize()

        logger.info("Initializing Developer Engine...")
        self.developer_engine = DeveloperEngine(
            db=self.db, config=self.config, automation_engine=self.automation_engine
        )
        await self.developer_engine.initialize()

        # Phase 5: Agent system
        logger.info("Initializing Agent Registry...")
        self.agent_registry = AgentRegistry(
            llm_client=self.llm_client,
            memory_engine=self.memory_engine,
            context_engine=self.context_engine,
            automation_engine=self.automation_engine,
        )
        await self.agent_registry.initialize()

        # Phase 6: Support services
        logger.info("Initializing System Monitor...")
        self.system_monitor = SystemMonitor(db=self.db, config=self.config)
        await self.system_monitor.initialize()

        logger.info("Initializing Plugin Manager...")
        self.plugin_manager = PluginManager(db=self.db, config=self.config, core=self)
        await self.plugin_manager.initialize()

        logger.info("Initializing Task Scheduler...")
        self.task_scheduler = TaskScheduler(db=self.db, config=self.config, core=self)
        await self.task_scheduler.initialize()

        # Phase 7: New engines
        from Services.network_scanner import NetworkScanner
        from Services.wifi_scanner import WiFiScanner
        from Services.hotspot_manager import HotspotManager
        from Services.github_integration import GitHubIntegration
        from Services.app_launcher import AppLauncher
        from Services.web_search import WebSearchEngine
        from Services.file_search import FileSearchEngine

        logger.info("Initializing Network Scanner...")
        self.network_scanner = NetworkScanner(db=self.db, config=self.config)
        await self.network_scanner.initialize()

        logger.info("Initializing WiFi Scanner...")
        self.wifi_scanner = WiFiScanner(db=self.db, config=self.config)
        await self.wifi_scanner.initialize()

        logger.info("Initializing Hotspot Manager...")
        self.hotspot_manager = HotspotManager(db=self.db, config=self.config)
        await self.hotspot_manager.initialize()

        logger.info("Initializing GitHub Integration...")
        self.github = GitHubIntegration(db=self.db, config=self.config)
        await self.github.initialize()

        logger.info("Initializing App Launcher...")
        self.app_launcher = AppLauncher(db=self.db, config=self.config)
        await self.app_launcher.initialize()

        logger.info("Initializing Web Search Engine...")
        self.web_search = WebSearchEngine(db=self.db, config=self.config)
        await self.web_search.initialize()

        logger.info("Initializing File Search Engine...")
        self.file_search = FileSearchEngine(db=self.db, config=self.config)
        await self.file_search.initialize()

        # Phase 8: AI & Automation engines
        from Services.news_weather import NewsEngine, WeatherEngine
        from Services.summarization import SummarizationEngine
        from Services.ai_hub import AIHub
        from Services.smart_automation import SmartAutomationEngine

        logger.info("Initializing AI Hub...")
        self.ai_hub = AIHub(db=self.db, config=self.config)
        await self.ai_hub.initialize()

        logger.info("Initializing News Engine...")
        self.news_engine = NewsEngine(db=self.db, config=self.config)
        await self.news_engine.initialize()

        logger.info("Initializing Weather Engine...")
        self.weather_engine = WeatherEngine(db=self.db, config=self.config)
        await self.weather_engine.initialize()

        logger.info("Initializing Summarization Engine...")
        self.summarizer = SummarizationEngine(db=self.db, config=self.config, llm_client=self.llm_client)
        await self.summarizer.initialize()

        logger.info("Initializing Smart Automation...")
        self.smart_auto = SmartAutomationEngine(db=self.db, config=self.config)
        await self.smart_auto.initialize()

        # Phase 9: Third batch engines
        from Services.terminal import TerminalEmulator
        from Services.clipboard_manager import ClipboardManager
        from Services.calculator import CalculatorEngine
        from Services.screenshot_ocr import ScreenshotEngine
        from Services.system_cleaner import SystemCleaner
        from Services.email_integration import EmailIntegration
        from Services.calendar_integration import CalendarIntegration
        from Services.note_taking import NoteTakingEngine
        from Services.pomodoro import PomodoroTimer
        from Services.benchmark import SystemBenchmark
        from Services.translation import TranslationEngine
        from Services.document_parser import DocumentParser
        from Services.vault import PasswordVault
        from Services.finance_tracker import FinanceTracker

        logger.info("Initializing Terminal Emulator...")
        self.terminal = TerminalEmulator(db=self.db, config=self.config)
        await self.terminal.initialize()

        logger.info("Initializing Clipboard Manager...")
        self.clipboard = ClipboardManager(db=self.db, config=self.config)
        await self.clipboard.initialize()

        logger.info("Initializing Calculator Engine...")
        self.calculator = CalculatorEngine(db=self.db, config=self.config)
        await self.calculator.initialize()

        logger.info("Initializing Screenshot Engine...")
        self.screenshot_engine = ScreenshotEngine(db=self.db, config=self.config)
        await self.screenshot_engine.initialize()

        logger.info("Initializing System Cleaner...")
        self.system_cleaner = SystemCleaner(db=self.db, config=self.config)
        await self.system_cleaner.initialize()

        logger.info("Initializing Email Integration...")
        self.email = EmailIntegration(db=self.db, config=self.config)
        await self.email.initialize()

        logger.info("Initializing Calendar Integration...")
        self.calendar = CalendarIntegration(db=self.db, config=self.config)
        await self.calendar.initialize()

        logger.info("Initializing Note Taking Engine...")
        self.notes = NoteTakingEngine(db=self.db, config=self.config)
        await self.notes.initialize()

        logger.info("Initializing Pomodoro Timer...")
        self.pomodoro = PomodoroTimer(db=self.db, config=self.config)
        await self.pomodoro.initialize()

        logger.info("Initializing System Benchmark...")
        self.benchmark = SystemBenchmark(db=self.db, config=self.config)
        await self.benchmark.initialize()

        logger.info("Initializing Translation Engine...")
        self.translator = TranslationEngine(db=self.db, config=self.config)
        await self.translator.initialize()

        logger.info("Initializing Document Parser...")
        self.doc_parser = DocumentParser(db=self.db, config=self.config)
        await self.doc_parser.initialize()

        logger.info("Initializing Password Vault...")
        self.vault = PasswordVault(db=self.db, config=self.config)
        await self.vault.initialize()

        logger.info("Initializing Finance Tracker...")
        self.finance = FinanceTracker(db=self.db, config=self.config)
        await self.finance.initialize()

    async def _start_services(self) -> None:
        """Start background services."""
        # Start system monitoring
        interval = self.config.monitoring.monitoring_interval_seconds if self.config else 5
        await self.system_monitor.start(interval_seconds=interval)

        # Start context monitoring
        await self.context_engine.start_monitoring(interval_seconds=interval)

        # Start task scheduler
        await self.task_scheduler.start()

        logger.info("Background services started")

    async def shutdown(self) -> None:
        """Gracefully shutdown HEXA OS."""
        logger.info("HEXA OS shutting down...")
        self._running = False

        # Stop all services
        if self.system_monitor:
            await self.system_monitor.stop()
        if self.context_engine:
            await self.context_engine.stop_monitoring()
        if self.task_scheduler:
            await self.task_scheduler.stop()
        if self.voice_engine:
            self.voice_engine.stop_listening()
        if self.vision_engine:
            self.vision_engine.stop_monitoring()

        # Persist conversation
        if self.memory_engine:
            await self.memory_engine.persist_conversation(self.session_id)

        # Close database
        if self.db:
            self.db.close()

        logger.info("HEXA OS shutdown complete")

    # â”€â”€ Main Processing Pipeline â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def process_input(
        self,
        user_input: str,
        source: str = "text",
        session_id: Optional[str] = None,
    ) -> dict:
        """Process user input through the full pipeline.

        Flow:
        1. Store conversation turn
        2. Detect intent (Reasoning Engine)
        3. Create execution plan (Planning Engine)
        4. Execute plan (Agent Registry / Automation)
        5. Generate response
        6. Store in memory
        """
        sid = session_id or self.session_id
        response = {
            "input": user_input,
            "source": source,
            "timestamp": datetime.now().isoformat(),
            "session_id": sid,
        }

        try:
            # Step 1: Store user turn
            if self.memory_engine:
                self.memory_engine.add_conversation_turn(
                    sid, "user", user_input
                )

            # Step 2: Reasoning - detect intent
            intent = await self.reasoning_engine.process(user_input, sid)
            response["intent"] = intent.to_dict()

            # Step 3: Create execution plan
            plan = await self.planning_engine.create_plan(
                intent_type=intent.type.value,
                parameters={**intent.entities, **intent.parameters},
            )
            response["plan"] = plan.to_dict()

            # Step 4: Execute plan
            plan = await self.planning_engine.execute_plan(
                plan,
                executor_callback=self._execute_task,
            )

            # Step 5: Generate response
            reply = await self._generate_response(intent, plan, user_input)
            response["reply"] = reply

            # Step 6: Store assistant turn
            if self.memory_engine:
                self.memory_engine.add_conversation_turn(
                    sid, "assistant", reply,
                    intent=intent.type.value,
                )

            # Step 7: Learn from interaction
            await self._learn_from_interaction(user_input, intent)

            # Step 8: Store in knowledge graph
            if self.knowledge_graph:
                await self.knowledge_graph.learn_relationship(
                    user_input[:50], intent.type.value, "has_intent",
                    context=user_input,
                )

        except Exception as e:
            logger.error(f"Input processing error: {e}")
            response["error"] = str(e)
            response["reply"] = f"I encountered an error processing your request: {e}"

        return response

    async def _execute_task(self, task) -> Any:
        """Execute a single task from the planning engine."""
        action = task.action

        # Check custom commands first
        if action in self._custom_commands:
            return await self._custom_commands[action](task.parameters)

        # Check custom intents
        if action in self._custom_intents:
            return await self._custom_intents[action](task.parameters)

        # Route to appropriate engine
        handlers = {
            "launch_application": lambda: self.automation_engine.launch_application(
                task.parameters.get("app_name", "")
            ),
            "close_application": lambda: self.automation_engine.close_application(
                task.parameters.get("app_name", "")
            ),
            "find_application": lambda: {"found": True, "app": task.parameters.get("app_name", "")},
            "verify_application": lambda: {"verified": True},
            "check_cpu": lambda: {"cpu_percent": self.system_monitor.metrics.cpu_percent},
            "check_memory": lambda: {
                "ram_percent": self.system_monitor.metrics.ram_percent,
                "used_gb": self.system_monitor.metrics.ram_used_gb,
            },
            "check_disk": lambda: {"disk_percent": self.system_monitor.metrics.disk_percent},
            "check_battery": lambda: {"battery_percent": self.system_monitor.metrics.battery_percent},
            "check_network": lambda: {"online": True},
            "generate_status_report": lambda: self._generate_status_report(),
            "execute_intent": lambda: self._execute_custom_intent(task.parameters),
            "deep_system_analysis": lambda: self.system_monitor.get_current_metrics(),
            "identify_optimization_targets": lambda: {"targets": ["startup_apps", "temp_files"]},
            "present_recommendations": lambda: {"recommendations": ["Clean temp files", "Disable unused startup apps"]},
            "apply_optimizations": lambda: {"applied": True},
            "get_system_status": lambda: self.system_monitor.get_current_metrics(),
            "check_system_status": lambda: self.system_monitor.get_health_summary(),
            "compile_briefing": lambda: self._compile_briefing(),
            "respond": lambda: {"message": "Processing complete"},
            # New handlers
            "scan_network": lambda: self.network_scanner.scan_network() if self.network_scanner else {},
            "scan_wifi": lambda: self.wifi_scanner.scan_networks() if self.wifi_scanner else {},
            "start_hotspot": lambda: self.hotspot_manager.start(
                ssid=task.parameters.get("ssid", "HEXA_Hotspot"),
                password=task.parameters.get("password"),
            ) if self.hotspot_manager else {},
            "stop_hotspot": lambda: self.hotspot_manager.stop() if self.hotspot_manager else False,
            "hotspot_status": lambda: self.hotspot_manager.get_status() if self.hotspot_manager else {},
            "github_repos": lambda: self.github.list_repos() if self.github else [],
            "github_issues": lambda: self.github.list_issues(
                task.parameters.get("repo", "")
            ) if self.github else [],
            "github_create_issue": lambda: self.github.create_issue(
                task.parameters.get("repo", ""),
                task.parameters.get("title", ""),
                task.parameters.get("body", ""),
            ) if self.github else None,
            "github_commits": lambda: self.github.list_commits(
                task.parameters.get("repo", "")
            ) if self.github else [],
            "github_search": lambda: self.github.search_repos(
                task.parameters.get("query", "")
            ) if self.github else [],
            "launch_app_smart": lambda: self.app_launcher.launch(
                task.parameters.get("app_name", "")
            ) if self.app_launcher else {},
            "search_apps": lambda: self.app_launcher.search_apps(
                task.parameters.get("query", "")
            ) if self.app_launcher else [],
            "web_search": lambda: self.web_search.search(
                task.parameters.get("query", "")
            ) if self.web_search else {},
            "search_files": lambda: self.file_search.search(
                task.parameters.get("query", ""),
                search_path=task.parameters.get("path"),
            ) if self.file_search else {},
            "search_recent_files": lambda: self.file_search.search_recent(
                hours=task.parameters.get("hours", 24),
            ) if self.file_search else {},
            # New Phase 8 handlers
            "get_news": lambda: self.news_engine.get_headlines(
                category=task.parameters.get("category", "general"),
            ) if self.news_engine else [],
            "search_news": lambda: self.news_engine.search_news(
                query=task.parameters.get("query", ""),
            ) if self.news_engine else [],
            "get_weather": lambda: self.weather_engine.get_current(
                city=task.parameters.get("city", "auto"),
            ) if self.weather_engine else {},
            "get_forecast": lambda: self.weather_engine.get_forecast(
                city=task.parameters.get("city", "auto"),
                days=task.parameters.get("days", 5),
            ) if self.weather_engine else [],
            "summarize": lambda: self.summarizer.summarize(
                text=task.parameters.get("text", ""),
                source_type=task.parameters.get("source_type", "text"),
            ) if self.summarizer else {},
            "summarize_email": lambda: self.summarizer.summarize_email(
                subject=task.parameters.get("subject", ""),
                body=task.parameters.get("body", ""),
                sender=task.parameters.get("sender", ""),
            ) if self.summarizer else {},
            "summarize_conversation": lambda: self.summarizer.summarize_conversation(
                messages=task.parameters.get("messages", []),
            ) if self.summarizer else {},
            "ai_complete": lambda: self.ai_hub.complete(
                prompt=task.parameters.get("prompt", ""),
                model=task.parameters.get("model"),
            ) if self.ai_hub else {},
            "ai_list_models": lambda: self.ai_hub.list_models() if self.ai_hub else [],
            "smart_routines": lambda: [r.to_dict() for r in self.smart_auto.get_routines()] if self.smart_auto else [],
            "execute_routine": lambda: self.smart_auto.execute_routine(
                routine_id=task.parameters.get("routine_id", ""),
            ) if self.smart_auto else {},
            # Third batch handlers
            "run_terminal": lambda: self.terminal.execute(
                command=task.parameters.get("command", ""),
                cwd=task.parameters.get("cwd"),
                timeout=task.parameters.get("timeout", 30),
            ) if self.terminal else {},
            "clipboard_copy": lambda: self.clipboard.copy(
                content=task.parameters.get("content", ""),
                source_app=task.parameters.get("source_app", ""),
            ) if self.clipboard else {},
            "clipboard_paste": lambda: self.clipboard.paste() if self.clipboard else {},
            "clipboard_history": lambda: self.clipboard.get_history() if self.clipboard else [],
            "clipboard_search": lambda: self.clipboard.search(task.parameters.get("query", "")) if self.clipboard else [],
            "calculate": lambda: self.calculator.calculate(task.parameters.get("expression", "")) if self.calculator else {},
            "unit_convert": lambda: self.calculator.convert(
                value=task.parameters.get("value", 0),
                from_unit=task.parameters.get("from_unit", ""),
                to_unit=task.parameters.get("to_unit", ""),
            ) if self.calculator else {},
            "screenshot": lambda: self.screenshot_engine.capture_full_screen() if self.screenshot_engine else {},
            "screenshot_window": lambda: self.screenshot_engine.capture_active_window() if self.screenshot_engine else {},
            "screenshot_ocr": lambda: self.screenshot_engine.capture_and_ocr() if self.screenshot_engine else {},
            "ocr_extract": lambda: self.screenshot_engine.ocr_extract(task.parameters.get("image_path")) if self.screenshot_engine else "",
            "clean_system": lambda: self.system_cleaner.clean_all() if self.system_cleaner else [],
            "clean_temp": lambda: self.system_cleaner.clean_temp() if self.system_cleaner else {},
            "disk_usage": lambda: self.system_cleaner.get_disk_usage() if self.system_cleaner else {},
            "email_list": lambda: self.email.get_emails(
                folder=task.parameters.get("folder", "inbox"),
                max_results=task.parameters.get("max_results", 20),
                unread_only=task.parameters.get("unread_only", False),
            ) if self.email else [],
            "email_send": lambda: self.email.send_email(
                to=task.parameters.get("to", ""),
                subject=task.parameters.get("subject", ""),
                body=task.parameters.get("body", ""),
            ) if self.email else {},
            "email_search": lambda: self.email.search(task.parameters.get("query", "")) if self.email else [],
            "email_unread": lambda: self.email.get_unread_count() if self.email else {},
            "calendar_events": lambda: self.calendar.get_events(
                days_ahead=task.parameters.get("days_ahead", 7),
            ) if self.calendar else [],
            "calendar_create": lambda: self.calendar.create_event(
                title=task.parameters.get("title", ""),
                start=task.parameters.get("start", ""),
                end=task.parameters.get("end", ""),
                description=task.parameters.get("description", ""),
                location=task.parameters.get("location", ""),
            ) if self.calendar else {},
            "note_create": lambda: self.notes.create(
                title=task.parameters.get("title", ""),
                content=task.parameters.get("content", ""),
                category=task.parameters.get("category", "general"),
                tags=task.parameters.get("tags"),
            ) if self.notes else {},
            "note_search": lambda: self.notes.search(task.parameters.get("query", "")) if self.notes else [],
            "note_list": lambda: self.notes.list_notes() if self.notes else [],
            "note_stats": lambda: self.notes.get_stats() if self.notes else {},
            "pomodoro_start": lambda: self.pomodoro.start(
                task=task.parameters.get("task", ""),
                minutes=task.parameters.get("minutes"),
            ) if self.pomodoro else {},
            "pomodoro_stop": lambda: self.pomodoro.stop() if self.pomodoro else {},
            "pomodoro_status": lambda: self.pomodoro.get_status() if self.pomodoro else {},
            "benchmark_run": lambda: self.benchmark.run_full_benchmark() if self.benchmark else {},
            "benchmark_cpu": lambda: self.benchmark.benchmark_cpu() if self.benchmark else {},
            "translate": lambda: self.translator.translate(
                text=task.parameters.get("text", ""),
                target_lang=task.parameters.get("target_lang", "en"),
                source_lang=task.parameters.get("source_lang"),
            ) if self.translator else {},
            "parse_document": lambda: self.doc_parser.parse(task.parameters.get("file_path", "")) if self.doc_parser else {},
            "vault_add": lambda: self.vault.add_entry(
                name=task.parameters.get("name", ""),
                username=task.parameters.get("username", ""),
                password=task.parameters.get("password", ""),
                url=task.parameters.get("url", ""),
            ) if self.vault else {},
            "vault_search": lambda: self.vault.search(task.parameters.get("query", "")) if self.vault else [],
            "vault_generate_password": lambda: self.vault.generate_password(
                length=task.parameters.get("length", 20),
            ) if self.vault else "",
            "stock_price": lambda: self.finance.get_stock_price(task.parameters.get("symbol", "")) if self.finance else {},
            "crypto_price": lambda: self.finance.get_crypto_price(task.parameters.get("symbol", "")) if self.finance else {},
            "expense_add": lambda: self.finance.add_expense(
                amount=task.parameters.get("amount", 0),
                category=task.parameters.get("category", ""),
                description=task.parameters.get("description", ""),
            ) if self.finance else {},
            "expense_summary": lambda: self.finance.get_expense_summary() if self.finance else {},
        }

        handler = handlers.get(action)
        if handler:
            try:
                result = handler()
                if inspect.isawaitable(result):
                    return await result
                return result
            except Exception as e:
                logger.warning(f"Handler '{action}' failed: {e}")
                return {"error": str(e), "action": action, "status": "failed"}

        return {"status": "executed", "action": action}

    async def _execute_custom_intent(self, parameters: dict) -> dict:
        """Execute a custom intent."""
        intent_type = parameters.get("intent_type", "")
        if intent_type in self._custom_intents:
            return await self._custom_intents[intent_type](parameters)
        return {"status": "unknown_intent", "intent": intent_type}

    async def _generate_response(self, intent, plan, user_input: str) -> str:
        """Generate a human-readable response."""
        # Check if any task failed
        failed = [t for t in plan.tasks if t.status.value == "failed"]
        if failed:
            return f"I encountered some issues: {failed[0].error if failed[0].error else 'Unknown error'}"

        # Generate based on intent type
        responses = {
            "launch_app": lambda: f"I've launched the application for you.",
            "close_app": lambda: f"The application has been closed.",
            "system_status": lambda: self._format_system_status(),
            "daily_brief": lambda: self._compile_briefing(),
            "continue_work": lambda: f"I've restored your workspace. Ready to continue where you left off.",
            "code_generate": lambda: f"Here's the code I generated based on your description.",
            "debug": lambda: f"I've analyzed the error. Here are my findings.",
        }

        generator = responses.get(intent.type.value)
        if generator:
            return generator()

        if plan.tasks:
            completed = sum(1 for t in plan.tasks if t.status.value == "completed")
            return f"Task completed. {completed}/{len(plan.tasks)} steps finished successfully."

        return f"I've processed your request: {user_input[:100]}"

    def _format_system_status(self) -> str:
        """Format system status as readable text."""
        m = self.system_monitor.metrics
        parts = [f"CPU: {m.cpu_percent:.0f}%", f"RAM: {m.ram_percent:.0f}%"]
        if m.battery_percent is not None:
            parts.append(f"Battery: {m.battery_percent:.0f}%")
        return "System status - " + ", ".join(parts)

    def _generate_status_report(self) -> dict:
        """Generate a complete status report."""
        return self.system_monitor.get_current_metrics()

    def _compile_briefing(self) -> str:
        """Compile a daily briefing."""
        m = self.system_monitor.metrics
        ctx = self.context_engine.get_current_context() if self.context_engine else {}

        parts = [
            "Daily Briefing:",
            f"- System: CPU {m.cpu_percent:.0f}%, RAM {m.ram_percent:.0f}%",
            f"- Time: {datetime.now().strftime('%I:%M %p, %A, %B %d')}",
        ]

        if m.battery_percent:
            parts.append(f"- Battery: {m.battery_percent:.0f}%")
        if ctx.get("user", {}).get("activity"):
            parts.append(f"- Current activity: {ctx['user']['activity']}")

        return "\n".join(parts)

    # â”€â”€ Learning â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def _learn_from_interaction(self, user_input: str, intent) -> None:
        """Learn preferences and patterns from interactions."""
        if not self.memory_engine:
            return

        # Learn app preferences
        if intent.type.value == "launch_app" and "app_name" in intent.entities:
            await self.memory_engine.learn_preference(
                "preferred_app",
                intent.entities["app_name"],
                confidence=0.6,
            )

        # Learn coding patterns
        if intent.type.value == "code_generate" and "language" in intent.entities:
            await self.memory_engine.learn_preference(
                "preferred_language",
                intent.entities["language"],
                confidence=0.5,
            )

    # â”€â”€ Command Registration â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def register_command(self, name: str, handler: Callable, description: str = "") -> None:
        """Register a custom command."""
        self._custom_commands[name] = handler
        logger.debug(f"Registered command: {name}")

    def register_intent(self, intent_name: str, handler: Callable) -> None:
        """Register a custom intent handler."""
        self._custom_intents[intent_name] = handler
        logger.debug(f"Registered intent: {intent_name}")

    def on_event(self, event_type: str, handler: Callable) -> None:
        """Register an event handler."""
        if event_type not in self._event_handlers:
            self._event_handlers[event_type] = []
        self._event_handlers[event_type].append(handler)

    # â”€â”€ Convenience Methods â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def system_status(self) -> dict:
        """Get complete system status."""
        return self.system_monitor.get_current_metrics()

    async def execute_automation(self, parameters: dict) -> dict:
        """Execute an automation action."""
        action_type = parameters.get("action", "")
        if action_type == "launch":
            result = await self.automation_engine.launch_application(
                parameters.get("app", "")
            )
            return {"success": result.success, "app": parameters.get("app", "")}
        return {"status": "executed"}

    async def voice_command(self, text: str) -> dict:
        """Process a voice command."""
        return await self.process_input(text, source="voice")

    def get_status(self) -> dict:
        """Get HEXA OS status."""
        return {
            "version": "1.0.0",
            "session_id": self.session_id,
            "initialized": self._initialized,
            "engines": {
                "memory": self.memory_engine is not None,
                "context": self.context_engine is not None,
                "reasoning": self.reasoning_engine is not None,
                "planning": self.planning_engine is not None,
                "voice": self.voice_engine is not None,
                "vision": self.vision_engine is not None,
                "automation": self.automation_engine is not None,
                "agents": self.agent_registry is not None,
                "knowledge": self.knowledge_graph is not None,
                "security": self.security_manager is not None,
                "monitor": self.system_monitor is not None,
                "plugins": self.plugin_manager is not None,
                "scheduler": self.task_scheduler is not None,
                "developer": self.developer_engine is not None,
                "notifications": self.notification_center is not None,
                "network_scanner": self.network_scanner is not None,
                "wifi_scanner": self.wifi_scanner is not None,
                "hotspot_manager": self.hotspot_manager is not None,
                "github": self.github is not None,
                "app_launcher": self.app_launcher is not None,
                "web_search": self.web_search is not None,
                "file_search": self.file_search is not None,
                "news_engine": self.news_engine is not None,
                "weather_engine": self.weather_engine is not None,
                "summarizer": self.summarizer is not None,
                "ai_hub": self.ai_hub is not None,
                "smart_auto": self.smart_auto is not None,
                "terminal": self.terminal is not None,
                "clipboard": self.clipboard is not None,
                "calculator": self.calculator is not None,
                "screenshot_engine": self.screenshot_engine is not None,
                "system_cleaner": self.system_cleaner is not None,
                "email": self.email is not None,
                "calendar": self.calendar is not None,
                "notes": self.notes is not None,
                "pomodoro": self.pomodoro is not None,
                "benchmark": self.benchmark is not None,
                "translator": self.translator is not None,
                "doc_parser": self.doc_parser is not None,
                "vault": self.vault is not None,
                "finance": self.finance is not None,
            },
            "system_health": self.system_monitor.get_health_summary() if self.system_monitor else "Unknown",
            "uptime": datetime.now().isoformat(),
        }

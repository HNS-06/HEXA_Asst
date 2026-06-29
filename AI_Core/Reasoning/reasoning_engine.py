"""
HEXA OS - Reasoning Engine
==============================
Handles intent recognition, task decomposition, and decision-making.
Processes natural language input and determines the best course of action.
"""

import json
import re
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class IntentType(Enum):
    # System operations
    LAUNCH_APP = "launch_app"
    CLOSE_APP = "close_app"
    SWITCH_APP = "switch_app"
    WINDOW_MANAGE = "window_manage"

    # File operations
    OPEN_FILE = "open_file"
    SEARCH_FILES = "search_files"
    MANAGE_FILES = "manage_files"

    # Information
    QUERY = "query"
    EXPLAIN = "explain"
    SUMMARIZE = "summarize"
    TRANSLATE = "translate"

    # Development
    CODE_GENERATE = "code_generate"
    CODE_EXPLAIN = "code_explain"
    DEBUG = "debug"
    RUN_CODE = "run_code"
    GIT_ACTION = "git_action"

    # System control
    SYSTEM_STATUS = "system_status"
    OPTIMIZE = "optimize"
    SETTINGS = "settings"

    # Automation
    CREATE_RULE = "create_rule"
    SCHEDULE_TASK = "schedule_task"
    SET_REMINDER = "set_reminder"

    # Communication
    DRAFT_EMAIL = "draft_email"
    CREATE_NOTE = "create_note"

    # Contextual
    CONTINUE_WORK = "continue_work"
    PREPARE_MEETING = "prepare_meeting"
    DAILY_BRIEF = "daily_brief"

    # Network & Connectivity
    SCAN_NETWORK = "scan_network"
    SCAN_WIFI = "scan_wifi"
    WIFI_CONNECT = "wifi_connect"
    WIFI_DISCONNECT = "wifi_disconnect"
    HOTSPOT_START = "hotspot_start"
    HOTSPOT_STOP = "hotspot_stop"
    HOTSPOT_STATUS = "hotspot_status"
    NETWORK_INFO = "network_info"

    # GitHub
    GITHUB_REPOS = "github_repos"
    GITHUB_ISSUES = "github_issues"
    GITHUB_CREATE_ISSUE = "github_create_issue"
    GITHUB_COMMITS = "github_commits"
    GITHUB_SEARCH = "github_search"
    GITHUB_NOTIFICATIONS = "github_notifications"

    # Enhanced App Control
    LAUNCH_APP_SMART = "launch_app_smart"
    SEARCH_APPS = "search_apps"
    RECENT_APPS = "recent_apps"
    RUNNING_PROCESSES = "running_processes"
    KILL_PROCESS = "kill_process"

    # Web
    WEB_SEARCH = "web_search"
    FETCH_URL = "fetch_url"

    # File Search
    SEARCH_FILES_DEEP = "search_files_deep"
    SEARCH_LARGE_FILES = "search_large_files"
    SEARCH_RECENT_FILES = "search_recent_files"
    FILE_INFO = "file_info"

    # News & Weather
    GET_NEWS = "get_news"
    SEARCH_NEWS = "search_news"
    GET_WEATHER = "get_weather"
    GET_FORECAST = "get_forecast"

    # Summarization
    SUMMARIZE_EMAIL = "summarize_email"
    SUMMARIZE_ARTICLE = "summarize_article"
    SUMMARIZE_CONVERSATION = "summarize_conversation"

    # AI
    AI_COMPLETE = "ai_complete"
    AI_MODELS = "ai_models"

    # Smart Automation
    SMART_ROUTINES = "smart_routines"
    EXECUTE_ROUTINE = "execute_routine"
    CREATE_ROUTINE = "create_routine"

    # Terminal
    RUN_COMMAND = "run_command"
    TERMINAL_HISTORY = "terminal_history"

    # Clipboard
    CLIPBOARD_COPY = "clipboard_copy"
    CLIPBOARD_PASTE = "clipboard_paste"
    CLIPBOARD_HISTORY = "clipboard_history"
    CLIPBOARD_SEARCH = "clipboard_search"

    # Calculator
    CALCULATE = "calculate"
    UNIT_CONVERT = "unit_convert"

    # Screenshot & OCR
    TAKE_SCREENSHOT = "take_screenshot"
    SCREENSHOT_OCR = "screenshot_ocr"

    # System Cleaner
    CLEAN_SYSTEM = "clean_system"
    CLEAN_TEMP = "clean_temp"
    DISK_USAGE = "disk_usage"

    # Email
    EMAIL_LIST = "email_list"
    EMAIL_SEND = "email_send"
    EMAIL_SEARCH = "email_search"
    EMAIL_UNREAD = "email_unread"

    # Calendar
    CALENDAR_EVENTS = "calendar_events"
    CALENDAR_CREATE = "calendar_create"

    # Notes
    NOTE_CREATE = "note_create"
    NOTE_SEARCH = "note_search"
    NOTE_LIST = "note_list"

    # Pomodoro
    POMODORO_START = "pomodoro_start"
    POMODORO_STOP = "pomodoro_stop"
    POMODORO_STATUS = "pomodoro_status"

    # Benchmark
    BENCHMARK_RUN = "benchmark_run"

    # Document Parser
    PARSE_DOCUMENT = "parse_document"

    # Password Vault
    VAULT_ADD = "vault_add"
    VAULT_SEARCH = "vault_search"
    VAULT_GENERATE_PASSWORD = "vault_generate_password"

    # Finance
    STOCK_PRICE = "stock_price"
    CRYPTO_PRICE = "crypto_price"
    EXPENSE_ADD = "expense_add"
    EXPENSE_SUMMARY = "expense_summary"

    # Fallback
    UNKNOWN = "unknown"
    CONVERSATION = "conversation"


@dataclass
class Intent:
    """Represents a parsed user intent."""
    type: IntentType = IntentType.UNKNOWN
    confidence: float = 0.0
    raw_text: str = ""
    entities: dict = field(default_factory=dict)
    parameters: dict = field(default_factory=dict)
    context_required: list[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "type": self.type.value,
            "confidence": self.confidence,
            "raw_text": self.raw_text,
            "entities": self.entities,
            "parameters": self.parameters,
            "context_required": self.context_required,
        }


@dataclass
class ReasoningChain:
    """A chain of reasoning steps leading to a decision."""
    steps: list[dict] = field(default_factory=list)
    conclusion: str = ""
    confidence: float = 0.0
    alternatives: list[dict] = field(default_factory=list)

    def add_step(self, step_type: str, description: str, data: Any = None) -> None:
        self.steps.append({
            "step": len(self.steps) + 1,
            "type": step_type,
            "description": description,
            "data": data,
        })

    def to_dict(self) -> dict:
        return {
            "steps": self.steps,
            "conclusion": self.conclusion,
            "confidence": self.confidence,
            "alternatives": self.alternatives,
        }


class ReasoningEngine:
    """Processes user input and determines intent, entities, and actions.

    Uses pattern matching, NLP heuristics, and LLM-assisted reasoning
    to understand user requests and plan appropriate responses.
    """

    # Intent detection patterns
    INTENT_PATTERNS = {
        IntentType.LAUNCH_APP: [
            r"(?:open|launch|start|run)\s+(?:the\s+)?(.+)",
            r"(?:can you|could you|please)\s+(?:open|launch|start|run)\s+(.+)",
        ],
        IntentType.CLOSE_APP: [
            r"(?:close|quit|exit|kill|terminate)\s+(?:the\s+)?(.+)",
        ],
        IntentType.SWITCH_APP: [
            r"(?:switch to|go to|focus)\s+(?:the\s+)?(.+)",
        ],
        IntentType.WINDOW_MANAGE: [
            r"(?:maximize|minimize|restore|resize|move)\s+(?:the\s+)?(?:window|app)?\s*(.*)",
        ],
        IntentType.OPEN_FILE: [
            r"(?:open|show|display)\s+(?:the\s+)?(?:file\s+)?(.+)",
        ],
        IntentType.SEARCH_FILES: [
            r"(?:search|find|look for|locate)\s+(?:files?\s+)?(?:named?\s+|called\s+)?(.+)",
        ],
        IntentType.QUERY: [
            r"(?:what|how|why|when|where|who|which)\s+(?:is|are|was|were|does|do|did|should|would|could|can)\s+(.+)",
            r"(?:tell me|explain|describe)\s+(?:about\s+)?(.+)",
        ],
        IntentType.CODE_GENERATE: [
            r"(?:write|create|generate|make|build)\s+(?:a\s+)?(?:[a-zA-Z0-9_-]+\s+)?(?:code|function|class|script|program|module)\s*(?:for|that|to)?\s*(.*)",
        ],
        IntentType.DEBUG: [
            r"(?:debug|fix|solve|troubleshoot)\s+(?:the\s+)?(.+)",
            r"(?:there(?:'s| is)\s+(?:an?\s+)?(?:error|bug|issue))\s*(.*)",
        ],
        IntentType.RUN_CODE: [
            r"(?:run|execute|play)\s+(?:the\s+)?(?:code|script|program)\s*(.*)",
        ],
        IntentType.GIT_ACTION: [
            r"(?:commit|push|pull|merge|branch|checkout|stash)\s*(.*)",
        ],
        IntentType.SUMMARIZE: [
            r"(?:summarize|summary|tldr|brief)\s+(?:the\s+|this\s+)?(.+)",
            r"(?:give\s+me\s+)?(?:a\s+)?(?:summary|brief|overview)\s+(?:of\s+)?(.*)",
        ],
        IntentType.SYSTEM_STATUS: [
            r"(?:system|computer|laptop|pc)\s+(?:status|health|stats|info|info)",
            r"(?:how(?:'s| is)\s+(?:my\s+)?(?:system|computer|laptop|battery|cpu|memory))",
        ],
        IntentType.OPTIMIZE: [
            r"(?:optimize|speed up|clean|boost|improve)\s+(?:my\s+)?(.+)",
        ],
        IntentType.SET_REMINDER: [
            r"(?:remind|reminder|set a reminder)\s+(?:me\s+)?(?:to\s+)?(.+)",
        ],
        IntentType.SCHEDULE_TASK: [
            r"(?:schedule|plan|add to calendar)\s+(.+)",
        ],
        IntentType.DRAFT_EMAIL: [
            r"(?:draft|write|compose)\s+(?:an?\s+)?email\s+(?:to\s+)?(.+)",
        ],
        IntentType.CREATE_NOTE: [
            r"(?:create|write|save|take)\s+(?:a\s+)?(?:note|notes)\s*(?:about|on)?\s*(.*)",
        ],
        IntentType.CONTINUE_WORK: [
            r"(?:continue|resume|go back to)\s+(?:my\s+)?(?:work|project|coding|task)\s*(.*)",
        ],
        IntentType.PREPARE_MEETING: [
            r"(?:prepare|get ready for|prep)\s+(?:for\s+)?(?:my\s+)?meeting\s*(.*)",
        ],
        IntentType.DAILY_BRIEF: [
            r"(?:daily|morning|today(?:'s)?)\s+(?:brief|briefing|summary|overview)",
        ],
        IntentType.EXPLAIN: [
            r"(?:explain|what does|how does|what is)\s+(.+)",
        ],
        IntentType.TRANSLATE: [
            r"(?:translate|translation)\s+(.+)\s+(?:to|into)\s+(.+)",
        ],
        IntentType.SETTINGS: [
            r"(?:change|set|update|configure|adjust)\s+(?:the\s+)?(?:settings?|config)\s*(.*)",
        ],
        # Network & Connectivity
        IntentType.SCAN_NETWORK: [
            r"(?:scan|discover|find|detect)\s+(?:nearby\s+)?(?:devices?|computers?|machines?)\s*(?:on\s+)?(?:the\s+)?(?:network|lan)?",
            r"(?:what(?:'s| is)\s+)?(?:connected\s+)?(?:to\s+)?(?:my\s+)?(?:network|lan|wifi)",
            r"(?:show|list)\s+(?:all\s+)?(?:connected\s+)?devices?",
        ],
        IntentType.SCAN_WIFI: [
            r"(?:scan|search|find|show|list)\s+(?:nearby\s+)?(?:wifi|wi-fi|wireless|networks?)",
            r"(?:what(?:'s| is)\s+)?(?:wifi|networks?)\s+(?:available|around|nearby)",
            r"(?:available|nearby)\s+(?:wifi|networks?)",
        ],
        IntentType.WIFI_CONNECT: [
            r"(?:connect|join)\s+(?:to\s+)?(?:wifi|network)\s+(.+)",
        ],
        IntentType.WIFI_DISCONNECT: [
            r"(?:disconnect|leave)\s+(?:from\s+)?(?:wifi|network)",
        ],
        IntentType.HOTSPOT_START: [
            r"(?:start|create|enable|turn on)\s+(?:a\s+)?(?:hotspot|mobile\s+hotspot|tethering|access\s+point)",
        ],
        IntentType.HOTSPOT_STOP: [
            r"(?:stop|disable|turn off|close)\s+(?:the\s+)?(?:hotspot|mobile\s+hotspot)",
        ],
        IntentType.HOTSPOT_STATUS: [
            r"(?:hotspot|mobile\s+hotspot)\s+(?:status|info|details?|clients?)",
        ],
        IntentType.NETWORK_INFO: [
            r"(?:my\s+)?(?:network|ip|internet)\s+(?:info|details?|status|address)",
            r"(?:what(?:'s| is)\s+)?(?:my\s+)?(?:ip|network)\s+(?:address|info)",
        ],
        # GitHub
        IntentType.GITHUB_REPOS: [
            r"(?:show|list|get|my)\s+(?:github\s+)?(?:repos|repositories)",
            r"(?:github\s+)?(?:repos|repositories)\s+(?:list|mine)",
        ],
        IntentType.GITHUB_ISSUES: [
            r"(?:show|list|get)\s+(?:github\s+)?(?:issues?|tickets?)\s*(?:for|in|on)?\s*(.+)?",
        ],
        IntentType.GITHUB_CREATE_ISSUE: [
            r"(?:create|open|file|submit)\s+(?:a\s+)?(?:github\s+)?(?:issue|ticket)\s*(?:for|in|on)?\s*(.+)?",
        ],
        IntentType.GITHUB_COMMITS: [
            r"(?:show|list|get)\s+(?:recent\s+)?(?:github\s+)?commits?",
            r"(?:github\s+)?commit\s+history",
        ],
        IntentType.GITHUB_SEARCH: [
            r"(?:search|find|look)\s+(?:on\s+)?github\s+(?:for\s+)?(.+)",
        ],
        IntentType.GITHUB_NOTIFICATIONS: [
            r"(?:github\s+)?(?:notifications?|alerts?|unread)",
        ],
        # Enhanced App Control
        IntentType.LAUNCH_APP_SMART: [
            r"(?:open|launch|start|run|execute)\s+(.+)",
        ],
        IntentType.SEARCH_APPS: [
            r"(?:search|find|look for)\s+(?:an?\s+)?(?:app|application|program|software)\s*(?:named?\s+|called\s+)?(.*)",
        ],
        IntentType.RECENT_APPS: [
            r"(?:recent|last|previous|history)\s+(?:apps?|applications?|programs?)",
            r"(?:what(?:'s| did)\s+)?(?:i|we)\s+(?:open|launch|use)\s+(?:recently|last|before)",
        ],
        IntentType.RUNNING_PROCESSES: [
            r"(?:running|active|current)\s+(?:processes?|apps?|programs?)",
            r"(?:what(?:'s| is)\s+)?(?:running|active|open)",
            r"(?:show|list)\s+(?:running\s+)?(?:processes?|tasks?)",
        ],
        IntentType.KILL_PROCESS: [
            r"(?:kill|close|end|terminate)\s+(?:the\s+)?(?:process|app|program)\s*(.+)?",
        ],
        # Web
        IntentType.WEB_SEARCH: [
            r"(?:search|google|look up|find online|query)\s+(?:for\s+)?(.+)",
            r"(?:what(?:'s| is| are)\s+)?(.+)\s+(?:online|on the internet|on the web)",
        ],
        IntentType.FETCH_URL: [
            r"(?:open|fetch|get|load|scrape)\s+(?:the\s+)?(?:url|webpage|website)\s+(.+)",
        ],
        # File Search
        IntentType.SEARCH_FILES_DEEP: [
            r"(?:deep\s+)?search\s+(?:for\s+)?(?:files?\s+)?(?:named?\s+|containing\s+)?(.+)",
            r"(?:find|locate)\s+(?:all\s+)?(?:files?\s+)?(?:named?\s+|called\s+|containing\s+)?(.+)",
        ],
        IntentType.SEARCH_LARGE_FILES: [
            r"(?:find|show|list)\s+(?:large|big|huge)\s+files?",
            r"(?:what(?:'s| are)\s+)?(?:the\s+)?(?:largest|biggest)\s+files?",
        ],
        IntentType.SEARCH_RECENT_FILES: [
            r"(?:find|show|list)\s+(?:recent|recently\s+modified|new|latest)\s+files?",
            r"(?:recent\s+files?|files?\s+(?:modified|created)\s+recently)",
        ],
        IntentType.FILE_INFO: [
            r"(?:info|details?|properties?)\s+(?:of|about|for)\s+(?:the\s+)?(?:file\s+)?(.+)",
        ],
        # News & Weather
        IntentType.GET_NEWS: [
            r"(?:show|get|read|fetch|latest)\s+(?:me\s+)?(?:the\s+)?(?:latest\s+)?(?:news|headlines?)",
            r"(?:what(?:'s| is)\s+)?(?:happening|new|in\s+the\s+news)",
            r"(?:news|headlines?)\s+(?:update|now|today)",
        ],
        IntentType.SEARCH_NEWS: [
            r"(?:search|find)\s+(?:news\s+)?(?:about|on|for)\s+(.+)",
            r"(?:news|articles?)\s+(?:about|on)\s+(.+)",
        ],
        IntentType.GET_WEATHER: [
            r"(?:what(?:'s| is)\s+)?(?:the\s+)?(?:weather|temperature|forecast)\s+(?:like\s+)?(?:in\s+|at\s+|for\s+)?(.*)",
            r"(?:how(?:'s| is)\s+)?(?:the\s+)?weather",
            r"(?:weather|temperature)\s+(?:in|at|for)\s+(.+)",
            r"(?:show|get|tell)\s+(?:me\s+)?(?:the\s+)?weather",
        ],
        IntentType.GET_FORECAST: [
            r"(?:forecast|forecast\s+weather)\s+(?:for\s+)?(.*)",
            r"(?:what(?:'s| is)\s+)?(?:the\s+)?(?:weather|forecast)\s+(?:going\s+to\s+be|like)\s+(?:tomorrow|this\s+week|next\s+\w+)",
        ],
        # Summarization
        IntentType.SUMMARIZE_EMAIL: [
            r"(?:summarize|summary)\s+(?:this\s+)?(?:email|mail|message)",
            r"(?:email|mail)\s+summary",
        ],
        IntentType.SUMMARIZE_ARTICLE: [
            r"(?:summarize|summary)\s+(?:this\s+)?(?:article|post|blog)",
            r"(?:article|post)\s+summary",
        ],
        IntentType.SUMMARIZE_CONVERSATION: [
            r"(?:summarize|summary)\s+(?:this\s+)?(?:conversation|chat|discussion|thread)",
            r"(?:chat|conversation)\s+summary",
        ],
        # AI
        IntentType.AI_COMPLETE: [
            r"(?:ask|tell|explain|what does|how does)\s+(?:the\s+)?ai\s+(.+)",
            r"(?:ai|llm|gpt|claude)\s+(.+)",
        ],
        IntentType.AI_MODELS: [
            r"(?:show|list|what)\s+(?:ai\s+)?(?:models?|llms?|available)",
            r"(?:which\s+)?(?:ai|llm)\s+(?:models?|are\s+available)",
        ],
        # Smart Automation
        IntentType.SMART_ROUTINES: [
            r"(?:show|list|get)\s+(?:my\s+)?(?:routines?|automations?|workflows?)",
            r"(?:what\s+)?(?:routines?|automations?)\s+(?:are|do\s+I\s+have)",
        ],
        IntentType.EXECUTE_ROUTINE: [
            r"(?:run|execute|start|trigger)\s+(?:the\s+)?(?:routine|automation)\s+(.+)",
        ],
        IntentType.CREATE_ROUTINE: [
            r"(?:create|make|add|new)\s+(?:a\s+)?(?:routine|automation|workflow)\s+(.+)",
        ],
        # Terminal
        IntentType.RUN_COMMAND: [
            r"(?:run|execute)\s+(?:the\s+)?(?:command|cmd)\s+(.+)",
            r"(?:terminal|shell|cmd)\s*:\s*(.+)",
            r"^\$\s+(.+)",
        ],
        IntentType.TERMINAL_HISTORY: [
            r"(?:show|list)\s+(?:command\s+)?(?:history|past\s+commands?)",
        ],
        # Clipboard
        IntentType.CLIPBOARD_COPY: [
            r"(?:copy|clip)\s+(?:this\s+)?(.+)",
            r"(?:save|store)\s+(?:to\s+)?(?:clipboard|clip)\s+(.+)",
        ],
        IntentType.CLIPBOARD_PASTE: [
            r"(?:paste|insert)\s+(?:from\s+)?(?:clipboard|clip)",
            r"what(?:'s| is)\s+(?:in\s+)?(?:the\s+)?(?:clipboard|clip)",
        ],
        IntentType.CLIPBOARD_HISTORY: [
            r"(?:show|list)\s+(?:clipboard\s+)?(?:history|items?)",
        ],
        IntentType.CLIPBOARD_SEARCH: [
            r"(?:search|find)\s+(?:in\s+)?(?:clipboard|clip)\s+(?:for\s+)?(.+)",
        ],
        # Calculator
        IntentType.CALCULATE: [
            r"(?:calculate|compute|eval|solve)\s+(.+)",
            r"(?:what(?:'s| is))\s+(\d+(?:\s*[\+\-\*/\^%]\s*\d+)+)",
            r"(\d+(?:\s*[\+\-\*/\^%]\s*\d+)+)",
        ],
        IntentType.UNIT_CONVERT: [
            r"(?:convert|change)\s+(\d+\.?\d*)\s*(\w+)\s+(?:to|into)\s+(\w+)",
            r"(\d+\.?\d*)\s*(\w+)\s+(?:to|in)\s+(\w+)",
        ],
        # Screenshot & OCR
        IntentType.TAKE_SCREENSHOT: [
            r"(?:take|capture|grab)\s+(?:a\s+)?(?:screenshot|screen\s+shot|screen\s+capture)",
            r"(?:screenshot|screen\s+shot)",
        ],
        IntentType.SCREENSHOT_OCR: [
            r"(?:screenshot|capture)\s+(?:and\s+)?(?:read|extract|ocr|scan)\s+(?:text|ocr)?",
            r"(?:ocr|read)\s+(?:text\s+)?(?:from\s+)?(?:screen|screenshot)",
        ],
        # System Cleaner
        IntentType.CLEAN_SYSTEM: [
            r"(?:clean|clear|purge)\s+(?:my\s+)?(?:system|pc|computer|laptop)",
            r"(?:free\s+)?(?:up\s+)?(?:disk\s+)?(?:space|storage)",
            r"(?:optimize|clean)\s+(?:disk|storage|drive)",
        ],
        IntentType.CLEAN_TEMP: [
            r"(?:clean|clear|delete|remove)\s+(?:temp|temporary|cache|cached)\s+(?:files?|data)?",
            r"(?:clear|empty)\s+(?:the\s+)?(?:recycle\s+bin|trash)",
        ],
        IntentType.DISK_USAGE: [
            r"(?:show|check|what(?:'s| is))\s+(?:disk|storage|drive)\s+(?:usage|space|status)",
            r"(?:how\s+much\s+)?(?:disk|storage|space)\s+(?:is|do\s+I)\s+(?:left|have|used)",
        ],
        # Email
        IntentType.EMAIL_LIST: [
            r"(?:show|check|get|read)\s+(?:my\s+)?(?:email|emails?|inbox|mail)",
            r"(?:what(?:'s| are)\s+)?(?:my\s+)?(?:new\s+)?(?:emails?|messages?|mail)",
        ],
        IntentType.EMAIL_SEND: [
            r"(?:send|email|write)\s+(?:an?\s+)?email\s+(?:to\s+)?(.+)",
            r"(?:email|mail)\s+(?:to\s+)?(.+?)(?:\s+(?:about|subject|regarding)\s+(.+))?",
        ],
        IntentType.EMAIL_SEARCH: [
            r"(?:search|find|look)\s+(?:in\s+)?(?:email|emails?|mail)\s+(?:for\s+)?(.+)",
        ],
        IntentType.EMAIL_UNREAD: [
            r"(?:how\s+many\s+)?(?:unread|new)\s+(?:emails?|messages?|mail)",
            r"(?:unread|new)\s+(?:email|mail)\s+(?:count|number)",
        ],
        # Calendar
        IntentType.CALENDAR_EVENTS: [
            r"(?:show|list|get|what(?:'s| are))\s+(?:my\s+)?(?:calendar|events?|meetings?|schedule)",
            r"(?:upcoming|next)\s+(?:events?|meetings?|appointments?)",
        ],
        IntentType.CALENDAR_CREATE: [
            r"(?:create|add|schedule|book)\s+(?:a\s+)?(?:meeting|event|appointment|calendar)\s*(.*)",
        ],
        # Notes
        IntentType.NOTE_CREATE: [
            r"(?:create|write|save|take|add)\s+(?:a\s+)?(?:note|notes?)\s*(?:about|on|titled?)?\s*(.*)",
        ],
        IntentType.NOTE_SEARCH: [
            r"(?:search|find|look)\s+(?:in\s+)?(?:my\s+)?(?:notes?)\s+(?:for\s+)?(.+)",
        ],
        IntentType.NOTE_LIST: [
            r"(?:show|list|get)\s+(?:my\s+)?(?:notes?|saved\s+notes?)",
        ],
        # Pomodoro
        IntentType.POMODORO_START: [
            r"(?:start|begin|set)\s+(?:a\s+)?(?:pomodoro|focus\s+timer|timer)\s*(?:for\s+(.+))?",
            r"(?:focus|concentrate)\s+(?:for\s+)?(\d+)\s+(?:minutes?|mins?)",
        ],
        IntentType.POMODORO_STOP: [
            r"(?:stop|end|cancel)\s+(?:the\s+)?(?:pomodoro|timer|focus)",
        ],
        IntentType.POMODORO_STATUS: [
            r"(?:pomodoro|timer|focus)\s+(?:status|time|remaining)",
            r"(?:how\s+much\s+)?(?:time\s+)?(?:left|remaining)\s+(?:on\s+)?(?:the\s+)?(?:timer|pomodoro)",
        ],
        # Benchmark
        IntentType.BENCHMARK_RUN: [
            r"(?:run|start|do)\s+(?:a\s+)?(?:benchmark|speed\s+test|performance\s+test)",
            r"(?:benchmark|speed\s+test)\s+(?:my\s+)?(?:system|pc|computer)",
        ],
        # Document Parser
        IntentType.PARSE_DOCUMENT: [
            r"(?:read|parse|extract|open)\s+(?:the\s+)?(?:document|file|pdf|docx)\s+(.+)",
        ],
        # Password Vault
        IntentType.VAULT_ADD: [
            r"(?:save|store|add)\s+(?:a\s+)?(?:password|credential|login)\s+(?:for\s+)?(.+)",
        ],
        IntentType.VAULT_SEARCH: [
            r"(?:search|find|look)\s+(?:in\s+)?(?:vault|passwords?|credentials?)\s+(?:for\s+)?(.+)",
        ],
        IntentType.VAULT_GENERATE_PASSWORD: [
            r"(?:generate|create|make)\s+(?:a\s+)?(?:password|passphrase|pwd)",
            r"(?:random|strong)\s+password",
        ],
        # Finance
        IntentType.STOCK_PRICE: [
            r"(?:what(?:'s| is)\s+)?(?:the\s+)?stock\s+(?:price\s+(?:of\s+)?)?(.+)",
            r"(?:stock|share|equity)\s+(?:price\s+(?:of\s+)?)?(.+)",
            r"(?:price\s+(?:of\s+)?|ticker\s+)(.+)",
        ],
        IntentType.CRYPTO_PRICE: [
            r"(?:what(?:'s| is)\s+)?(?:the\s+)?(?:price\s+(?:of\s+)?)?(?:bitcoin|btc|ethereum|eth|crypto|dogecoin|solana|sol)(?:\s+price)?",
            r"(?:crypto|bitcoin|btc|ethereum|eth)\s+(?:price|value|worth)",
        ],
        IntentType.EXPENSE_ADD: [
            r"(?:add|log|record|track)\s+(?:an?\s+)?(?:expense|spending|purchase)\s+(?:of\s+)?\$?(\d+\.?\d*)\s+(?:for|on|as)\s+(.+)",
        ],
        IntentType.EXPENSE_SUMMARY: [
            r"(?:show|get|what(?:'s| are))\s+(?:my\s+)?(?:expenses?|spending|budget)\s*(?:summary|report|total)?",
        ],
    }

    # App name aliases
    APP_ALIASES = {
        "chrome": "chrome",
        "google chrome": "chrome",
        "firefox": "firefox",
        "edge": "msedge",
        "vs code": "code",
        "visual studio code": "code",
        "vscode": "code",
        "cursor": "cursor",
        "terminal": "WindowsTerminal",
        "powershell": "pwsh",
        "notepad": "notepad",
        "explorer": "explorer",
        "file explorer": "explorer",
        "spotify": "spotify",
        "discord": "discord",
        "slack": "slack",
        "teams": "ms-teams",
        "zoom": "zoom",
        "obsidian": "obsidian",
        "figma": "figma",
        "photoshop": "photoshop",
        "excel": "excel",
        "word": "winword",
        "powerpoint": "powerpnt",
    }

    def __init__(self, llm_client=None, memory_engine=None, context_engine=None) -> None:
        self.llm_client = llm_client
        self.memory = memory_engine
        self.context = context_engine
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the reasoning engine."""
        self._initialized = True
        logger.info("Reasoning Engine initialized")

    async def process(self, user_input: str, session_id: str = "default") -> Intent:
        """Process user input and return the identified intent.

        Flow:
        1. Pattern matching for quick intent detection
        2. Entity extraction
        3. Context enrichment
        4. LLM-assisted refinement (if available)
        5. Confidence scoring
        """
        reasoning = ReasoningChain()

        # Step 1: Pattern-based intent detection
        intent = self._pattern_match(user_input)
        reasoning.add_step("pattern_match", f"Detected intent: {intent.type.value}", intent.to_dict())

        # Step 2: Entity extraction
        entities = self._extract_entities(user_input, intent.type)
        intent.entities = entities
        reasoning.add_step("entity_extraction", f"Extracted entities: {list(entities.keys())}", entities)

        # Step 3: Context enrichment
        if self.context:
            context_data = self.context.get_current_context()
            intent = self._enrich_with_context(intent, context_data)
            reasoning.add_step("context_enrichment", "Enriched intent with system context", context_data)

        # Step 4: LLM refinement (if available and confidence is low)
        if self.llm_client and intent.confidence < 0.7:
            intent = await self._llm_refine(user_input, intent, session_id, self.llm_client)
            reasoning.add_step("llm_refinement", f"LLM refined intent (conf={intent.confidence:.2f})", intent.to_dict())

        # Step 5: Memory recall for similar past interactions
        if self.memory and intent.type != IntentType.UNKNOWN:
            similar = await self.memory.recall(
                user_input, top_k=3, min_importance=0.3
            )
            if similar:
                intent.context_required = [m.content[:200] for m in similar[:2]]
                reasoning.add_step("memory_recall", f"Found {len(similar)} relevant memories")

        reasoning.conclusion = f"Intent: {intent.type.value} (confidence: {intent.confidence:.2f})"
        reasoning.confidence = intent.confidence

        logger.debug(f"Processed intent: {intent.type.value} ({intent.confidence:.2f})")
        return intent

    def _pattern_match(self, text: str) -> Intent:
        """Match user input against known patterns."""
        text_lower = text.lower().strip()
        best_match = Intent(IntentType.UNKNOWN, 0.0, text)

        for intent_type, patterns in self.INTENT_PATTERNS.items():
            for pattern in patterns:
                match = re.search(pattern, text_lower, re.IGNORECASE)
                if match:
                    confidence = 0.8
                    if len(match.group(0)) > len(text_lower) * 0.5:
                        confidence = 0.9

                    if intent_type == IntentType.CONVERSATION:
                        confidence = 0.6

                    if confidence > best_match.confidence:
                        best_match = Intent(
                            type=intent_type,
                            confidence=confidence,
                            raw_text=text,
                            entities={"matched_text": match.group(0)},
                        )
                        if match.lastindex and match.lastindex >= 1:
                            best_match.entities["primary_arg"] = match.group(1).strip()

        # If no pattern matched, check if it's conversational
        if best_match.type == IntentType.UNKNOWN:
            conversational = [
                r"^(?:hello|hi|hey|good morning|good evening)",
                r"(?:thank|thanks|please|sorry)",
                r"^(?:yes|no|ok|okay|sure|alright)",
                r"(?:how are you|what's up|what's new)",
            ]
            for pattern in conversational:
                if re.search(pattern, text_lower):
                    best_match.type = IntentType.CONVERSATION
                    best_match.confidence = 0.7
                    break

        return best_match

    def _extract_entities(self, text: str, intent_type: IntentType) -> dict:
        """Extract relevant entities based on intent type."""
        entities = {}

        if intent_type in (IntentType.LAUNCH_APP, IntentType.CLOSE_APP, IntentType.SWITCH_APP):
            arg = text.lower()
            for alias, canonical in self.APP_ALIASES.items():
                if alias in arg:
                    entities["app_name"] = canonical
                    entities["display_name"] = alias
                    break
            if "app_name" not in entities:
                # Try to extract the app name after the verb
                match = re.search(
                    r"(?:open|launch|start|run|close|quit|exit|switch to)\s+(?:the\s+)?(.+?)(?:\s+for me|\s+please|\s+now)?$",
                    text, re.IGNORECASE
                )
                if match:
                    entities["app_name"] = match.group(1).strip()

        elif intent_type == IntentType.OPEN_FILE:
            match = re.search(r"(?:open|show)\s+(?:the\s+)?(?:file\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["file_path"] = match.group(1).strip()

        elif intent_type == IntentType.SEARCH_FILES:
            match = re.search(r"(?:search|find|locate)\s+(?:files?\s+)?(?:named?\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["search_query"] = match.group(1).strip()

        elif intent_type == IntentType.CODE_GENERATE:
            match = re.search(
                r"(?:write|create|generate|make)\s+(?:a\s+)?(.+?)(?:\s+for|\s+that|\s+to|$)",
                text, re.IGNORECASE
            )
            if match:
                entities["code_description"] = match.group(1).strip()

        elif intent_type == IntentType.SET_REMINDER:
            match = re.search(r"(?:remind|reminder)\s+(?:me\s+)?(?:to\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["reminder_text"] = match.group(1).strip()
                time_match = re.search(r"(?:at|by|before|after)\s+(\d+(?::\d+)?(?:\s*(?:am|pm))?)", text, re.IGNORECASE)
                if time_match:
                    entities["reminder_time"] = time_match.group(1).strip()

        elif intent_type == IntentType.TRANSLATE:
            match = re.search(r"translate\s+(.+?)\s+(?:to|into)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["text_to_translate"] = match.group(1).strip()
                entities["target_language"] = match.group(2).strip()

        elif intent_type == IntentType.DRAFT_EMAIL:
            match = re.search(r"(?:draft|write|compose)\s+(?:an?\s+)?email\s+(?:to\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["recipient"] = match.group(1).strip()

        elif intent_type == IntentType.SCAN_WIFI:
            entities["action"] = "scan"

        elif intent_type == IntentType.WIFI_CONNECT:
            match = re.search(r"(?:connect|join)\s+(?:to\s+)?(?:wifi|network)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["ssid"] = match.group(1).strip()

        elif intent_type == IntentType.HOTSPOT_START:
            match = re.search(r"(?:start|create)\s+(?:a\s+)?hotspot\s*(?:named?\s+|called\s+|with\s+name\s+)?(.*)", text, re.IGNORECASE)
            if match and match.group(1).strip():
                entities["ssid"] = match.group(1).strip()
            match = re.search(r"(?:password|pass(?:word)?|key)\s+(?:is\s+|:?\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["password"] = match.group(1).strip()

        elif intent_type == IntentType.GITHUB_REPOS:
            entities["action"] = "list_repos"

        elif intent_type == IntentType.GITHUB_ISSUES:
            match = re.search(r"(?:for|in|on)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["repo"] = match.group(1).strip()

        elif intent_type == IntentType.GITHUB_CREATE_ISSUE:
            match = re.search(r"(?:for|in|on)\s+(.+?)(?:\s*[-:]\s*|\s+title\s+)", text, re.IGNORECASE)
            if match:
                entities["repo"] = match.group(1).strip()
            match = re.search(r"(?:title|about|titled?)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["title"] = match.group(1).strip()

        elif intent_type == IntentType.GITHUB_SEARCH:
            match = re.search(r"(?:search|find|look)\s+(?:on\s+)?github\s+(?:for\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.WEB_SEARCH:
            match = re.search(r"(?:search|google|look up|find online|query)\s+(?:for\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()
            else:
                match = re.search(r"(.+)\s+(?:online|on the internet|on the web)", text, re.IGNORECASE)
                if match:
                    entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.SEARCH_FILES_DEEP:
            match = re.search(r"(?:search|find|locate)\s+(?:for\s+)?(?:files?\s+)?(?:named?\s+|containing\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.SEARCH_LARGE_FILES:
            entities["action"] = "large_files"

        elif intent_type == IntentType.SEARCH_RECENT_FILES:
            entities["action"] = "recent_files"
            match = re.search(r"(?:last|past)\s+(\d+)\s+(?:hours?|days?|minutes?)", text, re.IGNORECASE)
            if match:
                entities["hours"] = int(match.group(1))

        elif intent_type == IntentType.SEARCH_APPS:
            match = re.search(r"(?:search|find|look for)\s+(?:an?\s+)?(?:app|application|program)\s*(?:named?\s+|called\s+)?(.*)", text, re.IGNORECASE)
            if match and match.group(1).strip():
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.RUNNING_PROCESSES:
            entities["action"] = "list_processes"

        elif intent_type == IntentType.KILL_PROCESS:
            match = re.search(r"(?:kill|close|end|terminate)\s+(?:the\s+)?(?:process|app|program)\s*(.+)?", text, re.IGNORECASE)
            if match and match.group(1).strip():
                entities["process_name"] = match.group(1).strip()

        elif intent_type == IntentType.GET_NEWS:
            entities["action"] = "headlines"
            match = re.search(r"(?:about|on|for)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["category"] = match.group(1).strip()

        elif intent_type == IntentType.SEARCH_NEWS:
            match = re.search(r"(?:about|on|for)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.GET_WEATHER:
            match = re.search(r"(?:in|at|for)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["city"] = match.group(1).strip()
            else:
                entities["city"] = "auto"

        elif intent_type == IntentType.GET_FORECAST:
            match = re.search(r"(?:for|in|at)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["city"] = match.group(1).strip()
            match = re.search(r"(?:tomorrow|this\s+week|next\s+(\w+))", text, re.IGNORECASE)
            if match:
                entities["days"] = 7 if "week" in match.group(0) else 1

        elif intent_type == IntentType.SUMMARIZE:
            match = re.search(r"(?:summarize|summary|tldr|brief)\s+(?:this\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["text"] = match.group(1).strip()

        elif intent_type in (IntentType.SUMMARIZE_EMAIL, IntentType.SUMMARIZE_ARTICLE, IntentType.SUMMARIZE_CONVERSATION):
            entities["source_type"] = intent_type.value.replace("summarize_", "")

        elif intent_type == IntentType.AI_COMPLETE:
            match = re.search(r"(?:ask|tell|explain|what does|how does)\s+(?:the\s+)?ai\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["prompt"] = match.group(1).strip()
            else:
                entities["prompt"] = text

        elif intent_type == IntentType.EXECUTE_ROUTINE:
            match = re.search(r"(?:run|execute|start|trigger)\s+(?:the\s+)?(?:routine|automation)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["routine_name"] = match.group(1).strip()

        elif intent_type == IntentType.CREATE_ROUTINE:
            match = re.search(r"(?:create|make|add|new)\s+(?:a\s+)?(?:routine|automation|workflow)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["routine_description"] = match.group(1).strip()

        elif intent_type == IntentType.RUN_COMMAND:
            match = re.search(r"(?:run|execute)\s+(?:the\s+)?(?:command|cmd)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["command"] = match.group(1).strip()
            else:
                match = re.search(r"(?:terminal|shell|cmd)\s*:\s*(.+)", text, re.IGNORECASE)
                if match:
                    entities["command"] = match.group(1).strip()
                else:
                    match = re.search(r"^\$\s+(.+)", text)
                    if match:
                        entities["command"] = match.group(1).strip()

        elif intent_type == IntentType.CLIPBOARD_COPY:
            match = re.search(r"(?:copy|clip)\s+(?:this\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["content"] = match.group(1).strip()

        elif intent_type == IntentType.CLIPBOARD_SEARCH:
            match = re.search(r"(?:search|find)\s+(?:in\s+)?(?:clipboard|clip)\s+(?:for\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.CALCULATE:
            match = re.search(r"(?:calculate|compute|eval|solve)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["expression"] = match.group(1).strip()
            else:
                entities["expression"] = text.strip()

        elif intent_type == IntentType.UNIT_CONVERT:
            match = re.search(r"(?:convert|change)\s+(\d+\.?\d*)\s*(\w+)\s+(?:to|into)\s+(\w+)", text, re.IGNORECASE)
            if not match:
                match = re.search(r"(\d+\.?\d*)\s*(\w+)\s+(?:to|in)\s+(\w+)", text, re.IGNORECASE)
            if match:
                entities["value"] = float(match.group(1))
                entities["from_unit"] = match.group(2).strip()
                entities["to_unit"] = match.group(3).strip()

        elif intent_type == IntentType.EMAIL_SEND:
            match = re.search(r"(?:send|email|write)\s+(?:an?\s+)?email\s+(?:to\s+)?(.+?)(?:\s+(?:about|subject|regarding)\s+(.+))?$", text, re.IGNORECASE)
            if match:
                entities["recipient"] = match.group(1).strip()
                if match.group(2):
                    entities["subject"] = match.group(2).strip()

        elif intent_type == IntentType.EMAIL_SEARCH:
            match = re.search(r"(?:search|find|look)\s+(?:in\s+)?(?:email|emails?|mail)\s+(?:for\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.CALENDAR_CREATE:
            match = re.search(r"(?:create|add|schedule|book)\s+(?:a\s+)?(?:meeting|event|appointment|calendar)\s*(.*)", text, re.IGNORECASE)
            if match:
                entities["title"] = match.group(1).strip() or "New Event"

        elif intent_type == IntentType.NOTE_CREATE:
            match = re.search(r"(?:create|write|save|take|add)\s+(?:a\s+)?(?:note|notes?)\s*(?:about|on|titled?)?\s*(.*)", text, re.IGNORECASE)
            if match:
                entities["title"] = match.group(1).strip() or "Untitled Note"

        elif intent_type == IntentType.NOTE_SEARCH:
            match = re.search(r"(?:search|find|look)\s+(?:in\s+)?(?:my\s+)?(?:notes?)\s+(?:for\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.POMODORO_START:
            match = re.search(r"(?:start|begin|set)\s+(?:a\s+)?(?:pomodoro|focus\s+timer|timer)\s*(?:for\s+(.+))?", text, re.IGNORECASE)
            if match:
                if match.group(1):
                    entities["task"] = match.group(1).strip()
            match = re.search(r"(\d+)\s+(?:minutes?|mins?)", text, re.IGNORECASE)
            if match:
                entities["minutes"] = int(match.group(1))

        elif intent_type == IntentType.PARSE_DOCUMENT:
            match = re.search(r"(?:read|parse|extract|open)\s+(?:the\s+)?(?:document|file|pdf|docx)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["file_path"] = match.group(1).strip()

        elif intent_type == IntentType.VAULT_ADD:
            match = re.search(r"(?:save|store|add)\s+(?:a\s+)?(?:password|credential|login)\s+(?:for\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["name"] = match.group(1).strip()

        elif intent_type == IntentType.VAULT_SEARCH:
            match = re.search(r"(?:search|find|look)\s+(?:in\s+)?(?:vault|passwords?|credentials?)\s+(?:for\s+)?(.+)", text, re.IGNORECASE)
            if match:
                entities["query"] = match.group(1).strip()

        elif intent_type == IntentType.STOCK_PRICE:
            match = re.search(r"(?:stock|share|equity)\s+(?:price\s+(?:of\s+)?)?(.+)", text, re.IGNORECASE)
            if not match:
                match = re.search(r"(?:what(?:'s| is)\s+)?(?:the\s+)?(?:stock\s+)?(?:price\s+(?:of\s+)?|ticker\s+)?(.+?)(?:\s+stock)?(?:\s*$)", text, re.IGNORECASE)
            if match:
                entities["symbol"] = match.group(1).strip()

        elif intent_type == IntentType.EXPENSE_ADD:
            match = re.search(r"(?:add|log|record|track)\s+(?:an?\s+)?(?:expense|spending|purchase)\s+(?:of\s+)?\$?(\d+\.?\d*)\s+(?:for|on|as)\s+(.+)", text, re.IGNORECASE)
            if match:
                entities["amount"] = float(match.group(1))
                entities["category"] = match.group(2).strip()

        return entities

    def _enrich_with_context(self, intent: Intent, context: dict) -> Intent:
        """Enrich intent with current system context."""
        active = context.get("system", {}).get("active_window", "")
        activity = context.get("user", {}).get("activity", "unknown")
        project = context.get("user", {}).get("current_project")

        if intent.type == IntentType.CONTINUE_WORK and project:
            intent.parameters["project_path"] = project

        if intent.type == IntentType.CODE_GENERATE:
            if activity == "coding":
                intent.confidence = min(intent.confidence + 0.1, 1.0)

        if intent.type == IntentType.OPTIMIZE:
            alerts = context.get("system", {})
            if alerts.get("cpu_percent", 0) > 80:
                intent.parameters["focus"] = "cpu"
            elif alerts.get("ram_percent", 0) > 80:
                intent.parameters["focus"] = "memory"

        return intent

    async def _llm_refine(
        self, user_input: str, initial_intent: Intent, session_id: str, llm_client=None
    ) -> Intent:
        """Use LLM to refine intent detection when confidence is low."""
        client = llm_client or self.llm_client
        if not client:
            return initial_intent

        context_text = ""
        if self.context:
            ctx = self.context.get_current_context()
            context_text = f"Active window: {ctx['system']['active_window']}, Activity: {ctx['user']['activity']}"

        prompt = f"""Classify this user request into one of these intents: {[i.value for i in IntentType]}.

User input: "{user_input}"
Current context: {context_text}

Respond with JSON: {{"intent": "<intent_type>", "confidence": <0.0-1.0>, "entities": {{}}}}"""

        try:
            response = await client.complete(prompt)
            result = json.loads(response)
            if "intent" in result:
                try:
                    intent_type = IntentType(result["intent"])
                    initial_intent.type = intent_type
                    initial_intent.confidence = result.get("confidence", 0.7)
                    initial_intent.entities.update(result.get("entities", {}))
                except ValueError:
                    pass
        except Exception as e:
            logger.debug(f"LLM refinement failed: {e}")

        return initial_intent

    def suggest_actions(self, intent: Intent) -> list[dict]:
        """Suggest possible actions based on the resolved intent."""
        suggestions = []

        action_map = {
            IntentType.LAUNCH_APP: [
                {"action": "launch_application", "priority": "high", "requires_permission": False}
            ],
            IntentType.CLOSE_APP: [
                {"action": "close_application", "priority": "high", "requires_permission": True}
            ],
            IntentType.SYSTEM_STATUS: [
                {"action": "get_system_status", "priority": "medium", "requires_permission": False}
            ],
            IntentType.OPTIMIZE: [
                {"action": "analyze_system", "priority": "medium", "requires_permission": False},
                {"action": "apply_optimizations", "priority": "high", "requires_permission": True},
            ],
            IntentType.CODE_GENERATE: [
                {"action": "generate_code", "priority": "high", "requires_permission": False}
            ],
            IntentType.DEBUG: [
                {"action": "analyze_error", "priority": "high", "requires_permission": False},
                {"action": "suggest_fix", "priority": "high", "requires_permission": False},
            ],
            IntentType.DAILY_BRIEF: [
                {"action": "gather_calendar", "priority": "medium", "requires_permission": False},
                {"action": "gather_emails", "priority": "medium", "requires_permission": False},
                {"action": "system_summary", "priority": "medium", "requires_permission": False},
                {"action": "generate_briefing", "priority": "high", "requires_permission": False},
            ],
            IntentType.CONTINUE_WORK: [
                {"action": "restore_workspace", "priority": "high", "requires_permission": False}
            ],
            IntentType.PREPARE_MEETING: [
                {"action": "gather_meeting_info", "priority": "high", "requires_permission": False},
                {"action": "generate_briefing", "priority": "high", "requires_permission": False},
            ],
            IntentType.RUN_COMMAND: [
                {"action": "run_terminal", "priority": "high", "requires_permission": False},
            ],
            IntentType.CLIPBOARD_COPY: [
                {"action": "clipboard_copy", "priority": "high", "requires_permission": False},
            ],
            IntentType.CLIPBOARD_PASTE: [
                {"action": "clipboard_paste", "priority": "medium", "requires_permission": False},
            ],
            IntentType.CLIPBOARD_HISTORY: [
                {"action": "clipboard_history", "priority": "medium", "requires_permission": False},
            ],
            IntentType.CALCULATE: [
                {"action": "calculate", "priority": "high", "requires_permission": False},
            ],
            IntentType.UNIT_CONVERT: [
                {"action": "unit_convert", "priority": "high", "requires_permission": False},
            ],
            IntentType.TAKE_SCREENSHOT: [
                {"action": "screenshot", "priority": "high", "requires_permission": False},
            ],
            IntentType.SCREENSHOT_OCR: [
                {"action": "screenshot_ocr", "priority": "high", "requires_permission": False},
            ],
            IntentType.CLEAN_SYSTEM: [
                {"action": "clean_system", "priority": "high", "requires_permission": True},
            ],
            IntentType.CLEAN_TEMP: [
                {"action": "clean_temp", "priority": "high", "requires_permission": True},
            ],
            IntentType.DISK_USAGE: [
                {"action": "disk_usage", "priority": "medium", "requires_permission": False},
            ],
            IntentType.EMAIL_LIST: [
                {"action": "email_list", "priority": "high", "requires_permission": False},
            ],
            IntentType.EMAIL_SEND: [
                {"action": "email_send", "priority": "high", "requires_permission": True},
            ],
            IntentType.CALENDAR_EVENTS: [
                {"action": "calendar_events", "priority": "high", "requires_permission": False},
            ],
            IntentType.CALENDAR_CREATE: [
                {"action": "calendar_create", "priority": "high", "requires_permission": True},
            ],
            IntentType.NOTE_CREATE: [
                {"action": "note_create", "priority": "high", "requires_permission": False},
            ],
            IntentType.NOTE_LIST: [
                {"action": "note_list", "priority": "medium", "requires_permission": False},
            ],
            IntentType.POMODORO_START: [
                {"action": "pomodoro_start", "priority": "high", "requires_permission": False},
            ],
            IntentType.POMODORO_STOP: [
                {"action": "pomodoro_stop", "priority": "medium", "requires_permission": False},
            ],
            IntentType.BENCHMARK_RUN: [
                {"action": "benchmark_run", "priority": "high", "requires_permission": False},
            ],
            IntentType.PARSE_DOCUMENT: [
                {"action": "parse_document", "priority": "high", "requires_permission": False},
            ],
            IntentType.VAULT_ADD: [
                {"action": "vault_add", "priority": "high", "requires_permission": True},
            ],
            IntentType.VAULT_SEARCH: [
                {"action": "vault_search", "priority": "medium", "requires_permission": False},
            ],
            IntentType.VAULT_GENERATE_PASSWORD: [
                {"action": "vault_generate_password", "priority": "medium", "requires_permission": False},
            ],
            IntentType.STOCK_PRICE: [
                {"action": "stock_price", "priority": "high", "requires_permission": False},
            ],
            IntentType.CRYPTO_PRICE: [
                {"action": "crypto_price", "priority": "high", "requires_permission": False},
            ],
            IntentType.EXPENSE_ADD: [
                {"action": "expense_add", "priority": "medium", "requires_permission": True},
            ],
            IntentType.EXPENSE_SUMMARY: [
                {"action": "expense_summary", "priority": "medium", "requires_permission": False},
            ],
        }

        return action_map.get(intent.type, [{"action": "respond", "priority": "low", "requires_permission": False}])

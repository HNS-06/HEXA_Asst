"""
HEXA OS - Services Package
"""

from .system_monitor import SystemMonitor
from .ollama_service import OllamaService
from .terminal import TerminalEmulator
from .clipboard_manager import ClipboardManager
from .calculator import CalculatorEngine
from .screenshot_ocr import ScreenshotEngine
from .system_cleaner import SystemCleaner
from .email_integration import EmailIntegration
from .calendar_integration import CalendarIntegration
from .note_taking import NoteTakingEngine
from .pomodoro import PomodoroTimer
from .benchmark import SystemBenchmark
from .translation import TranslationEngine
from .document_parser import DocumentParser
from .vault import PasswordVault
from .finance_tracker import FinanceTracker
from .network_scanner import NetworkScanner
from .wifi_scanner import WiFiScanner
from .hotspot_manager import HotspotManager
from .github_integration import GitHubIntegration
from .app_launcher import AppLauncher
from .web_search import WebSearchEngine
from .file_search import FileSearchEngine
from .news_weather import NewsEngine, WeatherEngine
from .summarization import SummarizationEngine
from .ai_hub import AIHub
from .smart_automation import SmartAutomationEngine

__all__ = [
    "SystemMonitor", "OllamaService",
    "TerminalEmulator", "ClipboardManager", "CalculatorEngine",
    "ScreenshotEngine", "SystemCleaner", "EmailIntegration",
    "CalendarIntegration", "NoteTakingEngine", "PomodoroTimer",
    "SystemBenchmark", "TranslationEngine", "DocumentParser",
    "PasswordVault", "FinanceTracker",
    "NetworkScanner", "WiFiScanner", "HotspotManager",
    "GitHubIntegration", "AppLauncher", "WebSearchEngine",
    "FileSearchEngine", "NewsEngine", "WeatherEngine",
    "SummarizationEngine", "AIHub", "SmartAutomationEngine",
]

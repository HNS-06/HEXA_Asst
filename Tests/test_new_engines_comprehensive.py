"""
HEXA OS - Comprehensive Tests for New Engines
=============================================
Tests for the 14 third-batch engines:
Terminal, Clipboard, Calculator, Screenshot, System Cleaner,
Email, Calendar, Notes, Pomodoro, Benchmark, Translation,
Document Parser, Vault, Finance.
"""

import asyncio
import os
import tempfile
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch


# ── Terminal Emulator ──────────────────────────────────────────────

class TestTerminalEmulator:
    @pytest.fixture
    def terminal(self):
        from Services.terminal import TerminalEmulator
        return TerminalEmulator()

    @pytest.mark.asyncio
    async def test_initialize(self, terminal):
        await terminal.initialize()
        status = terminal.get_status()
        assert status["initialized"] is True
        assert status["shell"] == "powershell"

    @pytest.mark.asyncio
    async def test_execute_simple(self, terminal):
        await terminal.initialize()
        result = await terminal.execute("echo hello")
        assert result.return_code == 0
        assert "hello" in result.output

    @pytest.mark.asyncio
    async def test_execute_dangerous_blocked(self, terminal):
        await terminal.initialize()
        result = await terminal.execute("format C:")
        assert result.return_code == -1
        assert "blocked" in result.output.lower()

    @pytest.mark.asyncio
    async def test_history(self, terminal):
        await terminal.initialize()
        await terminal.execute("echo test1")
        await terminal.execute("echo test2")
        history = terminal.get_history()
        assert len(history) >= 2

    @pytest.mark.asyncio
    async def test_search_history(self, terminal):
        await terminal.initialize()
        await terminal.execute("echo alpha")
        await terminal.execute("echo beta")
        results = terminal.search_history("alpha")
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_alias(self, terminal):
        await terminal.initialize()
        terminal.add_alias("hello", "echo hello")
        result = await terminal.execute("hello")
        assert "hello" in result.output

    @pytest.mark.asyncio
    async def test_set_cwd(self, terminal):
        await terminal.initialize()
        result = terminal.set_cwd(tempfile.gettempdir())
        assert result is True
        assert terminal._cwd == os.path.abspath(tempfile.gettempdir())


# ── Clipboard Manager ──────────────────────────────────────────────

class TestClipboardManager:
    @pytest.fixture
    def clipboard(self):
        from Services.clipboard_manager import ClipboardManager
        return ClipboardManager()

    @pytest.mark.asyncio
    async def test_initialize(self, clipboard):
        await clipboard.initialize()
        status = clipboard.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_copy_and_paste(self, clipboard):
        await clipboard.initialize()
        item = await clipboard.copy("test content")
        assert item.content == "test content"
        assert item.content_type == "text"

    @pytest.mark.asyncio
    async def test_history(self, clipboard):
        await clipboard.initialize()
        await clipboard.copy("item1")
        await clipboard.copy("item2")
        history = await clipboard.get_history()
        assert len(history) >= 2

    @pytest.mark.asyncio
    async def test_search(self, clipboard):
        await clipboard.initialize()
        await clipboard.copy("hello world")
        await clipboard.copy("foo bar")
        results = await clipboard.search("hello")
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_pin(self, clipboard):
        await clipboard.initialize()
        item = await clipboard.copy("pinnable")
        await clipboard.pin(0)
        pinned = await clipboard.get_pinned()
        assert len(pinned) >= 1

    @pytest.mark.asyncio
    async def test_clear(self, clipboard):
        await clipboard.initialize()
        await clipboard.copy("temp")
        count = await clipboard.clear(keep_pinned=False)
        assert count >= 0

    @pytest.mark.asyncio
    async def test_content_detection(self, clipboard):
        await clipboard.initialize()
        code_item = await clipboard.copy("def hello(): pass")
        assert code_item.content_type == "code"


# ── Calculator Engine ──────────────────────────────────────────────

class TestCalculatorEngine:
    @pytest.fixture
    def calc(self):
        from Services.calculator import CalculatorEngine
        return CalculatorEngine()

    @pytest.mark.asyncio
    async def test_initialize(self, calc):
        await calc.initialize()
        status = calc.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_basic_math(self, calc):
        await calc.initialize()
        result = await calc.calculate("2 + 2")
        assert result.result == "4"

    @pytest.mark.asyncio
    async def test_complex_expression(self, calc):
        await calc.initialize()
        result = await calc.calculate("(10 + 5) * 2")
        assert result.result == "30"

    @pytest.mark.asyncio
    async def test_percentage(self, calc):
        await calc.initialize()
        result = await calc.calculate("what is 15% of 200")
        assert result.result_numeric == 30.0

    @pytest.mark.asyncio
    async def test_unit_conversion(self, calc):
        await calc.initialize()
        result = await calc.convert(100, "km", "miles")
        assert result is not None
        assert result.result_numeric > 60

    @pytest.mark.asyncio
    async def test_temperature_conversion(self, calc):
        await calc.initialize()
        result = await calc.convert(100, "c", "f")
        assert result is not None
        assert result.result_numeric == 212.0

    @pytest.mark.asyncio
    async def test_statistics(self, calc):
        await calc.initialize()
        result = await calc.calculate("mean(1, 2, 3, 4, 5)")
        assert result.result_numeric == 3.0

    @pytest.mark.asyncio
    async def test_history(self, calc):
        await calc.initialize()
        await calc.calculate("1 + 1")
        await calc.calculate("2 + 2")
        history = calc.get_history()
        assert len(history) >= 2


# ── Screenshot Engine ──────────────────────────────────────────────

class TestScreenshotEngine:
    @pytest.fixture
    def screenshot(self):
        from Services.screenshot_ocr import ScreenshotEngine
        return ScreenshotEngine()

    @pytest.mark.asyncio
    async def test_initialize(self, screenshot):
        await screenshot.initialize()
        status = screenshot.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_history_empty(self, screenshot):
        await screenshot.initialize()
        history = screenshot.get_history()
        assert len(history) == 0


# ── System Cleaner ─────────────────────────────────────────────────

class TestSystemCleaner:
    @pytest.fixture
    def cleaner(self):
        from Services.system_cleaner import SystemCleaner
        return SystemCleaner()

    @pytest.mark.asyncio
    async def test_initialize(self, cleaner):
        await cleaner.initialize()
        status = cleaner.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_disk_usage(self, cleaner):
        await cleaner.initialize()
        usage = await cleaner.get_disk_usage()
        assert isinstance(usage, dict)
        assert len(usage) > 0

    @pytest.mark.asyncio
    async def test_startup_programs(self, cleaner):
        await cleaner.initialize()
        programs = await cleaner.get_startup_programs()
        assert isinstance(programs, list)


# ── Email Integration ──────────────────────────────────────────────

class TestEmailIntegration:
    @pytest.fixture
    def email(self):
        from Services.email_integration import EmailIntegration
        return EmailIntegration()

    @pytest.mark.asyncio
    async def test_initialize(self, email):
        await email.initialize()
        status = email.get_status()
        assert status["initialized"] is True
        assert status["provider"] == "none"

    @pytest.mark.asyncio
    async def test_get_emails_no_provider(self, email):
        await email.initialize()
        emails = await email.get_emails()
        assert emails == []

    @pytest.mark.asyncio
    async def test_send_email_no_provider(self, email):
        await email.initialize()
        result = await email.send_email("test@test.com", "Subject", "Body")
        assert result is False


# ── Calendar Integration ──────────────────────────────────────────

class TestCalendarIntegration:
    @pytest.fixture
    def calendar(self):
        from Services.calendar_integration import CalendarIntegration
        return CalendarIntegration()

    @pytest.mark.asyncio
    async def test_initialize(self, calendar):
        await calendar.initialize()
        status = calendar.get_status()
        assert status["initialized"] is True
        assert status["provider"] == "none"

    @pytest.mark.asyncio
    async def test_get_events_no_provider(self, calendar):
        await calendar.initialize()
        events = await calendar.get_events()
        assert events == []

    @pytest.mark.asyncio
    async def test_create_event_local(self, calendar):
        await calendar.initialize()
        event = await calendar.create_event("Test Meeting", "2026-07-01T10:00:00", "2026-07-01T11:00:00")
        assert event.title == "Test Meeting"


# ── Note Taking Engine ────────────────────────────────────────────

class TestNoteTakingEngine:
    @pytest.fixture
    def notes(self):
        from Services.note_taking import NoteTakingEngine
        return NoteTakingEngine()

    @pytest.mark.asyncio
    async def test_initialize(self, notes):
        await notes.initialize()
        status = notes.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_create_note(self, notes):
        await notes.initialize()
        note = await notes.create("Test Note", "Hello world")
        assert note.title == "Test Note"
        assert note.word_count == 2

    @pytest.mark.asyncio
    async def test_list_notes(self, notes):
        await notes.initialize()
        await notes.create("Note 1")
        await notes.create("Note 2")
        all_notes = await notes.list_notes()
        assert len(all_notes) >= 2

    @pytest.mark.asyncio
    async def test_search_notes(self, notes):
        await notes.initialize()
        await notes.create("Python Tips", "Use list comprehensions")
        await notes.create("Java Tips", "Use streams")
        results = await notes.search("Python")
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_update_note(self, notes):
        await notes.initialize()
        note = await notes.create("Original", "Content")
        success = await notes.update(note.id, title="Updated")
        assert success is True
        updated = await notes.get(note.id)
        assert updated.title == "Updated"

    @pytest.mark.asyncio
    async def test_delete_note(self, notes):
        await notes.initialize()
        note = await notes.create("To Delete")
        success = await notes.delete(note.id)
        assert success is True

    @pytest.mark.asyncio
    async def test_pin_note(self, notes):
        await notes.initialize()
        note = await notes.create("Pinnable")
        await notes.pin(note.id)
        updated = await notes.get(note.id)
        assert updated.is_pinned is True

    @pytest.mark.asyncio
    async def test_stats(self, notes):
        await notes.initialize()
        await notes.create("A", "word " * 10)
        stats = await notes.get_stats()
        assert stats["total_notes"] >= 1
        assert stats["total_words"] >= 10


# ── Pomodoro Timer ────────────────────────────────────────────────

class TestPomodoroTimer:
    @pytest.fixture
    def pomodoro(self):
        from Services.pomodoro import PomodoroTimer
        return PomodoroTimer()

    @pytest.mark.asyncio
    async def test_initialize(self, pomodoro):
        await pomodoro.initialize()
        status = pomodoro.get_status()
        assert status["initialized"] is True
        assert status["running"] is False

    @pytest.mark.asyncio
    async def test_start_stop(self, pomodoro):
        await pomodoro.initialize()
        session = await pomodoro.start(task="Test", minutes=1)
        assert session.duration_minutes == 1
        assert pomodoro.get_status()["running"] is True
        await pomodoro.stop()
        assert pomodoro.get_status()["running"] is False

    @pytest.mark.asyncio
    async def test_pause_resume(self, pomodoro):
        await pomodoro.initialize()
        await pomodoro.start(minutes=5)
        await pomodoro.pause()
        assert pomodoro.get_status()["paused"] is True
        await pomodoro.resume()
        assert pomodoro.get_status()["paused"] is False
        await pomodoro.stop()

    @pytest.mark.asyncio
    async def test_stats(self, pomodoro):
        await pomodoro.initialize()
        stats = pomodoro.get_stats()
        assert "total_sessions" in stats
        assert "total_work_hours" in stats


# ── System Benchmark ──────────────────────────────────────────────

class TestSystemBenchmark:
    @pytest.fixture
    def benchmark(self):
        from Services.benchmark import SystemBenchmark
        return SystemBenchmark()

    @pytest.mark.asyncio
    async def test_initialize(self, benchmark):
        await benchmark.initialize()
        status = benchmark.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_benchmark_cpu(self, benchmark):
        await benchmark.initialize()
        result = await benchmark.benchmark_cpu()
        assert result.score > 0
        assert result.duration_ms > 0

    @pytest.mark.asyncio
    async def test_benchmark_ram(self, benchmark):
        await benchmark.initialize()
        result = await benchmark.benchmark_ram()
        assert result.score > 0

    @pytest.mark.asyncio
    async def test_benchmark_disk(self, benchmark):
        await benchmark.initialize()
        result = await benchmark.benchmark_disk()
        assert result.score > 0
        assert "write_speed_mb_s" in result.details

    @pytest.mark.asyncio
    async def test_history(self, benchmark):
        await benchmark.initialize()
        await benchmark.benchmark_cpu()
        history = benchmark.get_history()
        assert len(history) >= 1


# ── Translation Engine ────────────────────────────────────────────

class TestTranslationEngine:
    @pytest.fixture
    def translator(self):
        from Services.translation import TranslationEngine
        return TranslationEngine()

    @pytest.mark.asyncio
    async def test_initialize(self, translator):
        await translator.initialize()
        status = translator.get_status()
        assert status["initialized"] is True
        assert status["languages"] > 0

    @pytest.mark.asyncio
    async def test_translate_free_api(self, translator):
        await translator.initialize()
        result = await translator.translate("hello", "es")
        assert result.translated_text != ""
        assert result.target_lang == "es"

    @pytest.mark.asyncio
    async def test_detect_language(self, translator):
        await translator.initialize()
        lang = await translator.detect_language("hola mundo")
        assert lang != ""

    @pytest.mark.asyncio
    async def test_get_languages(self, translator):
        await translator.initialize()
        langs = translator.get_languages()
        assert "en" in langs
        assert "es" in langs


# ── Document Parser ───────────────────────────────────────────────

class TestDocumentParser:
    @pytest.fixture
    def parser(self):
        from Services.document_parser import DocumentParser
        return DocumentParser()

    @pytest.mark.asyncio
    async def test_initialize(self, parser):
        await parser.initialize()
        status = parser.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_parse_text_file(self, parser):
        await parser.initialize()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("Hello World\nThis is a test.")
            tmp_path = f.name
        try:
            result = await parser.parse(tmp_path)
            assert "Hello World" in result.content
            assert result.file_type == ".txt"
        finally:
            os.unlink(tmp_path)

    @pytest.mark.asyncio
    async def test_parse_nonexistent(self, parser):
        await parser.initialize()
        result = await parser.parse("nonexistent_file.txt")
        assert "not found" in result.content.lower()

    @pytest.mark.asyncio
    async def test_batch_parse(self, parser):
        await parser.initialize()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("File 1")
            path1 = f.name
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("File 2")
            path2 = f.name
        try:
            results = await parser.batch_parse([path1, path2])
            assert len(results) == 2
        finally:
            os.unlink(path1)
            os.unlink(path2)


# ── Password Vault ────────────────────────────────────────────────

class TestPasswordVault:
    @pytest.fixture
    def vault(self, tmp_path):
        from Services.vault import PasswordVault
        v = PasswordVault()
        v._vault_path = tmp_path / "test_vault.enc"
        return v

    @pytest.mark.asyncio
    async def test_initialize(self, vault):
        await vault.initialize()
        status = vault.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_add_entry(self, vault):
        await vault.initialize()
        entry = await vault.add_entry("GitHub", "user@email.com", "pass123", url="https://github.com")
        assert entry.name == "GitHub"
        assert entry.username == "user@email.com"

    @pytest.mark.asyncio
    async def test_search(self, vault):
        await vault.initialize()
        await vault.add_entry("GitHub", "user@email.com", "pass123")
        await vault.add_entry("Gmail", "user@gmail.com", "pass456")
        results = await vault.search("github")
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_generate_password(self, vault):
        await vault.initialize()
        pwd = vault.generate_password(length=20)
        assert len(pwd) == 20

    @pytest.mark.asyncio
    async def test_check_strength(self, vault):
        await vault.initialize()
        weak = vault.check_strength("123")
        strong = vault.check_strength("MyStr0ng!Pass#2024")
        assert strong["score"] > weak["score"]

    @pytest.mark.asyncio
    async def test_delete_entry(self, vault):
        await vault.initialize()
        entry = await vault.add_entry("ToDelete", "u", "p")
        success = await vault.delete_entry(entry.id)
        assert success is True


# ── Finance Tracker ───────────────────────────────────────────────

class TestFinanceTracker:
    @pytest.fixture
    def finance(self):
        from Services.finance_tracker import FinanceTracker
        return FinanceTracker()

    @pytest.mark.asyncio
    async def test_initialize(self, finance):
        await finance.initialize()
        status = finance.get_status()
        assert status["initialized"] is True

    @pytest.mark.asyncio
    async def test_add_expense(self, finance):
        await finance.initialize()
        expense = await finance.add_expense(25.50, "food", "Lunch")
        assert expense["amount"] == 25.50
        assert expense["category"] == "food"

    @pytest.mark.asyncio
    async def test_expense_summary(self, finance):
        await finance.initialize()
        await finance.add_expense(10, "transport")
        await finance.add_expense(20, "food")
        summary = await finance.get_expense_summary()
        assert summary["total"] == 30.0
        assert summary["count"] == 2

    @pytest.mark.asyncio
    async def test_get_expenses(self, finance):
        await finance.initialize()
        await finance.add_expense(5, "misc")
        expenses = await finance.get_expenses(days=1)
        assert len(expenses) >= 1


# ── Integration Test: Reasoning + Planning for new intents ────────

class TestNewIntentsIntegration:
    @pytest.fixture
    def reasoning(self):
        from AI_Core.Reasoning.reasoning_engine import ReasoningEngine
        return ReasoningEngine()

    @pytest.mark.asyncio
    async def test_calculate_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("calculate 2+2")
        assert intent.type.value == "calculate"

    @pytest.mark.asyncio
    async def test_screenshot_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("take a screenshot")
        assert intent.type.value == "take_screenshot"

    @pytest.mark.asyncio
    async def test_clean_system_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("purge system")
        assert intent.type.value == "clean_system"

    @pytest.mark.asyncio
    async def test_email_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("get emails")
        assert intent.type.value == "email_list"

    @pytest.mark.asyncio
    async def test_calendar_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("list calendar events")
        assert intent.type.value == "calendar_events"

    @pytest.mark.asyncio
    async def test_note_create_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("save note about meeting")
        assert intent.type.value == "create_note"

    @pytest.mark.asyncio
    async def test_pomodoro_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("begin pomodoro for work")
        assert intent.type.value == "pomodoro_start"

    @pytest.mark.asyncio
    async def test_benchmark_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("benchmark my system")
        assert intent.type.value == "benchmark_run"

    @pytest.mark.asyncio
    async def test_translate_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("translate hello to spanish")
        assert intent.type.value == "translate"

    @pytest.mark.asyncio
    async def test_stock_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("stock price of AAPL")
        assert intent.type.value == "stock_price"

    @pytest.mark.asyncio
    async def test_vault_gen_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("generate a password")
        assert intent.type.value == "vault_generate_password"

    @pytest.mark.asyncio
    async def test_parse_document_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("read the document report.pdf")
        assert intent.type.value == "parse_document"

    @pytest.mark.asyncio
    async def test_run_command_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("$ dir")
        assert intent.type.value == "run_command"

    @pytest.mark.asyncio
    async def test_clipboard_copy_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("copy hello world")
        assert intent.type.value == "clipboard_copy"

    @pytest.mark.asyncio
    async def test_expense_add_intent(self, reasoning):
        await reasoning.initialize()
        intent = await reasoning.process("add expense of $25 for food")
        assert intent.type.value == "expense_add"

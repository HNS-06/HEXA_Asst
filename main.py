"""
HEXA OS - Main Entry Point
================================
Starts the AI Operating System and all its services.
"""

import asyncio
import signal
import sys
import os
import re
from pathlib import Path
from typing import Any

# Ensure we're in the right directory
os.chdir(Path(__file__).parent)

from AI_Core.config_manager import config
from AI_Core.core import HEXACore
from AI_Core.logger import HEXALogger


async def main():
    """Main entry point for HEXA OS."""

    # Initialize logging
    HEXALogger.initialize(
        log_dir="Logs",
        level=config.system.log_level if config else "INFO",
    )

    # Load configuration
    config.load("config.toml")

    # Create and initialize the core
    core = HEXACore(config=config)

    # Handle graceful shutdown
    loop = asyncio.get_event_loop()

    def signal_handler():
        asyncio.create_task(core.shutdown())

    if sys.platform == "win32":
        # Windows signal handling
        import signal as sig
        for s in (sig.SIGINT, sig.SIGTERM):
            try:
                loop.add_signal_handler(s, signal_handler)
            except NotImplementedError:
                pass
    else:
        for s in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(s, signal_handler)

    try:
        await core.initialize()

        # Warm up STT model so first detection isn't slow
        if core.voice_engine and core.voice_engine._stt_model:
            try:
                import numpy as np
                dummy = np.zeros(16000, dtype=np.float32)
                list(core.voice_engine._stt_model.transcribe(dummy, language="en")[0])
            except Exception:
                pass
            print("  Voice: STT model warmed up")

        # Voice command callback
        async def voice_callback(event: str, data: Any = None) -> None:
            if event == "command_received" and data:
                command_text = getattr(data, "text", str(data))
                from loguru import logger
                logger.info(f"Voice Command: {command_text}")

                # Voice shortcuts for quick actions
                cmd_lower = command_text.lower().strip()
                voice_shortcuts = {
                    "timer": lambda: core.pomodoro.start(task="Voice focus session"),
                    "stop timer": lambda: core.pomodoro.stop(),
                    "pomodoro": lambda: core.pomodoro.get_status(),
                    "screenshot": lambda: core.screenshot_engine.capture_full_screen(),
                    "clipboard": lambda: core.clipboard.paste(),
                    "clean": lambda: core.system_cleaner.clean_all(),
                    "benchmark": lambda: core.benchmark.run_full_benchmark(),
                    "emails": lambda: core.email.get_emails(max_results=5),
                    "calendar": lambda: core.calendar.get_events(days_ahead=1),
                    "notes": lambda: core.notes.list_notes(),
                    "password": lambda: core.vault.generate_password(),
                    "weather": lambda: core.weather_engine.get_current("auto"),
                    "news": lambda: core.news_engine.get_headlines(max_results=5),
                    "stock": lambda: core.finance.get_stock_price("AAPL"),
                    "crypto": lambda: core.finance.get_crypto_price("bitcoin"),
                    "disk": lambda: core.system_cleaner.get_disk_usage(),
                    "processes": lambda: core.app_launcher.get_running_processes(),
                    "network": lambda: core.network_scanner.scan_network(),
                    "wifi": lambda: core.wifi_scanner.scan_networks(),
                    "routines": lambda: core.smart_auto.get_routines(),
                    "terminal": lambda: core.terminal.execute("echo HEXA OS Ready"),
                    "translate": lambda: core.translator.translate("hello", "es"),
                }

                for shortcut, handler in voice_shortcuts.items():
                    if cmd_lower == shortcut:
                        result = await handler()
                        if core.voice_engine:
                            if isinstance(result, str):
                                await core.voice_engine.speak(result)
                            else:
                                await core.voice_engine.speak(f"Done: {shortcut}")
                        return

                response = await core.process_input(command_text, source="voice")
                reply = response.get("reply", "")
                if reply and core.voice_engine:
                    await core.voice_engine.speak(reply)

        # Start background voice loop
        if core.voice_engine:
            asyncio.create_task(core.voice_engine.listen_for_wake_word(voice_callback))

        # Print startup banner
        print()
        print("=" * 60)
        print("  HEXA OS v1.0.0 - AI Operating System")
        print("  Status: ONLINE")
        print("=" * 60)
        print()
        print("  Engines loaded:")
        status = core.get_status()
        for engine, loaded in status["engines"].items():
            state = "READY" if loaded else "OFFLINE"
            print(f"    [{state:>7}] {engine.capitalize()}")
        print()
        print(f"  System: {core.system_monitor.get_health_summary()}")
        print()
        print("  Say 'HEXA' to wake me up.")
        print("  Press Ctrl+C to shutdown.")
        print("=" * 60)
        print()

        # Run the main loop
        await run_interactive_loop(core)

    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"\nFatal error: {e}")
    finally:
        await core.shutdown()
        print("\nHEXA OS has been shut down safely.")


async def run_interactive_loop(core: HEXACore):
    """Run the interactive command loop."""
    print("HEXA OS is ready. Type your commands or 'help' for options.\n")
    voice_mode_enabled = False
    if core.voice_engine and core.voice_engine.get_status().get("tts_available"):
        voice_mode_enabled = True

    while True:
        try:
            user_input = await asyncio.get_event_loop().run_in_executor(
                None, lambda: input("\n> ").strip()
            )

            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit", "shutdown"):
                break

            if user_input.lower() == "help":
                print_help()
                continue

            if user_input.lower() == "voice":
                voice_mode_enabled = not voice_mode_enabled
                state_str = "ENABLED" if voice_mode_enabled else "DISABLED"
                print(f"\nVoice mode {state_str}")
                if voice_mode_enabled and core.voice_engine:
                    status = core.voice_engine.get_status()
                    if not status.get("tts_available"):
                        print("  [Warning: Text-To-Speech is not available on this system]")
                continue

            if user_input.lower() == "status":
                status = core.get_status()
                print(f"\nHEXA OS Status:")
                print(f"  Version: {status['version']}")
                print(f"  Session: {status['session_id']}")
                print(f"  System: {status['system_health']}")
                print(f"  Engines: {sum(1 for v in status['engines'].values() if v)}/{len(status['engines'])} active")
                continue

            if user_input.lower() == "system":
                metrics = await core.system_status()
                print(f"\nSystem Metrics:")
                print(f"  CPU: {metrics.get('cpu', {}).get('percent', 0):.1f}%")
                ram = metrics.get('ram', {})
                print(f"  RAM: {ram.get('percent', 0):.1f}% ({ram.get('used_gb', 0):.1f}/{ram.get('total_gb', 0):.1f} GB)")
                disk = metrics.get('disk', {})
                print(f"  Disk: {disk.get('percent', 0):.1f}% ({disk.get('used_gb', 0):.1f}/{disk.get('total_gb', 0):.1f} GB)")
                bat = metrics.get('battery', {})
                if bat.get('percent') is not None:
                    print(f"  Battery: {bat['percent']:.0f}% {'(Charging)' if bat.get('charging') else ''}")
                continue

            if user_input.lower() == "agents":
                statuses = core.agent_registry.get_all_statuses()
                print("\nAgent Status:")
                for agent_id, status in statuses.items():
                    print(f"  [{status['status']:>8}] {agent_id} - Tasks: {status['tasks_completed']}, Errors: {status['errors']}")
                continue

            if user_input.lower() == "memory":
                stats = await core.memory_engine.get_stats()
                print(f"\nMemory Stats:")
                print(f"  Total memories: {stats.get('total_memories', 0)}")
                print(f"  Cache size: {stats.get('cache_size', 0)}")
                for cat, count in stats.get('by_category', {}).items():
                    print(f"    {cat}: {count}")
                continue

            # --- Network & WiFi Commands ---
            if user_input.lower() == "scan-network":
                print("\nScanning network...")
                devices = await core.network_scanner.scan_network()
                print(f"\nFound {len(devices)} devices:")
                for d in devices:
                    ports = ", ".join(str(p) for p in d.open_ports[:5]) if d.open_ports else "none"
                    print(f"  [{d.ip:>15}] {d.hostname or 'Unknown':<30} {d.device_type:<15} Ports: {ports}")
                continue

            if user_input.lower() == "scan-wifi":
                print("\nScanning WiFi networks...")
                networks = await core.wifi_scanner.scan_networks()
                print(f"\nFound {len(networks)} networks:")
                for n in sorted(networks, key=lambda x: x.signal_percent, reverse=True):
                    conn = " *" if n.is_connected else ""
                    print(f"  {n.ssid:<30} Signal: {n.signal_percent:>3}%  {n.band:<8} {n.auth}{conn}")
                continue

            if user_input.lower() == "wifi-info":
                info = await core.wifi_scanner.get_current_connection()
                print(f"\nWiFi Connection:")
                for k, v in info.items():
                    print(f"  {k}: {v}")
                continue

            if user_input.lower() == "hotspot":
                print("\nStarting mobile hotspot...")
                status = await core.hotspot_manager.start()
                print(f"  SSID: {status.ssid}")
                print(f"  Password: {status.password}")
                print(f"  Status: {'Active' if status.is_active else 'Failed'}")
                continue

            if user_input.lower() == "hotspot-stop":
                await core.hotspot_manager.stop()
                print("\nHotspot stopped.")
                continue

            if user_input.lower() == "hotspot-status":
                status = await core.hotspot_manager.get_status()
                print(f"\nHotspot Status:")
                for k, v in status.items():
                    print(f"  {k}: {v}")
                continue

            # --- GitHub Commands ---
            if user_input.lower() == "gh-repos":
                print("\nFetching GitHub repositories...")
                repos = await core.github.list_repos()
                print(f"\nRepositories ({len(repos)}):")
                for r in repos:
                    print(f"  {r.full_name:<40} [{r.language or 'N/A':>10}] ★{r.stars}  Fork:{r.forks}")
                continue

            if user_input.lower().startswith("gh-search "):
                query = user_input[10:].strip()
                print(f"\nSearching GitHub for '{query}'...")
                repos = await core.github.search_repos(query)
                print(f"\nResults ({len(repos)}):")
                for r in repos:
                    print(f"  {r.full_name:<40} [{r.language or 'N/A':>10}] ★{r.stars}")
                    if r.description:
                        print(f"    {r.description[:80]}")
                continue

            if user_input.lower().startswith("gh-issues "):
                repo = user_input[10:].strip()
                print(f"\nFetching issues for {repo}...")
                issues = await core.github.list_issues(repo)
                print(f"\nIssues ({len(issues)}):")
                for i in issues:
                    tag = "PR" if i.is_pr else "Issue"
                    labels = ", ".join(i.labels) if i.labels else ""
                    print(f"  #{i.number} [{tag}] {i.title[:60]}  {labels}")
                continue

            if user_input.lower().startswith("gh-commits "):
                repo = user_input[11:].strip()
                print(f"\nFetching commits for {repo}...")
                commits = await core.github.list_commits(repo)
                print(f"\nRecent Commits ({len(commits)}):")
                for c in commits:
                    print(f"  {c['sha']}  {c['message'][:60]}  ({c['author']})")
                continue

            if user_input.lower() == "gh-notifications":
                print("\nFetching GitHub notifications...")
                notifs = await core.github.get_notifications()
                print(f"\nNotifications ({len(notifs)}):")
                for n in notifs:
                    print(f"  [{n['type']}] {n['repo']}: {n['title'][:60]}")
                continue

            # --- App Commands ---
            if user_input.lower().startswith("launch "):
                app = user_input[7:].strip()
                print(f"\nLaunching {app}...")
                result = await core.app_launcher.launch(app)
                if result.get("success"):
                    print(f"  Launched: {result.get('display_name', app)} (PID: {result.get('pid', 'N/A')})")
                else:
                    print(f"  Failed: {result.get('error', 'Unknown error')}")
                continue

            if user_input.lower().startswith("apps-search "):
                query = user_input[12:].strip()
                print(f"\nSearching for '{query}'...")
                apps = await core.app_launcher.search_apps(query)
                print(f"\nResults ({len(apps)}):")
                for a in apps:
                    print(f"  {a.get('name', ''):<30} [{a.get('type', '')}]  {a.get('path', '')}")
                continue

            if user_input.lower() == "recent-apps":
                recent = await core.app_launcher.get_recent()
                print(f"\nRecent Apps ({len(recent)}):")
                for a in recent:
                    print(f"  {a['display_name']:<30}  {a['timestamp']}")
                continue

            if user_input.lower() == "processes":
                procs = await core.app_launcher.get_running_processes()
                print(f"\nTop Processes ({len(procs)}):")
                print(f"  {'PID':<10} {'Name':<30} {'CPU%':>6} {'RAM MB':>10}")
                print(f"  {'-'*60}")
                for p in procs[:20]:
                    print(f"  {p['pid']:<10} {p['name']:<30} {p['cpu_percent']:>5.1f}% {p['memory_mb']:>9.1f}")
                continue

            # --- Web Dashboard ---
            if user_input.lower() in ("web", "dashboard", "ui"):
                print("\nStarting HEXA OS Web Dashboard...")
                print("  URL: http://127.0.0.1:8420")
                print("  Press Ctrl+C to stop the server.\n")
                try:
                    import uvicorn
                    from Web.dashboard import create_app
                    app = create_app(core)
                    config_uvi = uvicorn.Config(app, host="127.0.0.1", port=8420, log_level="info")
                    server = uvicorn.Server(config_uvi)
                    await server.serve()
                except ImportError:
                    print("  [Error] uvicorn not installed. Run: pip install uvicorn[standard]")
                except KeyboardInterrupt:
                    print("\n  Dashboard stopped.")
                continue

            # --- Terminal Commands ---
            if user_input.lower().startswith("cmd "):
                command = user_input[4:].strip()
                print(f"\nExecuting: {command}")
                result = await core.terminal.execute(command)
                print(f"\n{result.output}")
                print(f"  [Exit code: {result.return_code}, {result.duration_ms:.0f}ms]")
                continue

            if user_input.lower() == "cmd-history":
                history = core.terminal.get_history()
                print(f"\nCommand History ({len(history)}):")
                for c in history[-20:]:
                    print(f"  ${c.command}  [{c.return_code}]  {c.duration_ms:.0f}ms")
                continue

            # --- Clipboard Commands ---
            if user_input.lower() == "clip":
                content = await core.clipboard.paste()
                print(f"\nClipboard: {content[:200] if content else '(empty)'}")
                continue

            if user_input.lower() == "clip-history":
                items = await core.clipboard.get_history()
                print(f"\nClipboard History ({len(items)}):")
                for i, item in enumerate(items[:20]):
                    preview = item.content[:60].replace("\n", " ")
                    pinned = " [PINNED]" if item.is_pinned else ""
                    print(f"  {i:>2}. [{item.content_type}] {preview}{pinned}")
                continue

            if user_input.lower().startswith("clip-copy "):
                content = user_input[10:].strip()
                item = await core.clipboard.copy(content)
                print(f"\nCopied to clipboard: {item.content[:60]}")
                continue

            # --- Calculator Commands ---
            if user_input.lower().startswith("calc "):
                expr = user_input[5:].strip()
                result = await core.calculator.calculate(expr)
                print(f"\n{result.expression} = {result.result}")
                if result.steps:
                    print(f"  Steps: {' -> '.join(result.steps)}")
                continue

            if user_input.lower().startswith("convert "):
                parts = user_input[8:].strip().split()
                if len(parts) >= 3:
                    try:
                        value = float(parts[0])
                        from_unit = parts[1]
                        to_unit = parts[2]
                        result = await core.calculator.convert(value, from_unit, to_unit)
                        if result:
                            print(f"\n{result.result}")
                        else:
                            print(f"\nConversion not found: {from_unit} -> {to_unit}")
                    except ValueError:
                        print("\nUsage: convert <value> <from_unit> <to_unit>")
                continue

            # --- Screenshot Commands ---
            if user_input.lower() == "screenshot":
                print("\nCapturing screen...")
                result = await core.screenshot_engine.capture_full_screen()
                print(f"\nScreenshot saved: {result.file_path}")
                if result.width:
                    print(f"  Size: {result.width}x{result.height}")
                continue

            if user_input.lower() == "screenshot-ocr":
                print("\nCapturing and extracting text...")
                result = await core.screenshot_engine.capture_and_ocr()
                print(f"\nScreenshot: {result.file_path}")
                if result.ocr_text:
                    print(f"\nExtracted Text:\n{result.ocr_text[:2000]}")
                else:
                    print("  [No text extracted - install pytesseract for OCR]")
                continue

            # --- System Cleaner Commands ---
            if user_input.lower() == "clean":
                print("\nCleaning system...")
                results = await core.system_cleaner.clean_all()
                total_deleted = 0
                total_freed = 0.0
                for r in results:
                    total_deleted += r.files_deleted
                    total_freed += r.space_freed_mb
                    if r.files_deleted > 0:
                        print(f"  {r.category}: {r.files_deleted} files, {r.space_freed_mb:.1f} MB")
                print(f"\nTotal: {total_deleted} files deleted, {total_freed:.1f} MB freed")
                continue

            if user_input.lower() == "disk":
                usage = await core.system_cleaner.get_disk_usage()
                print("\nDisk Usage:")
                for drive, info in usage.items():
                    print(f"  {drive}: {info['used_gb']:.1f}/{info['total_gb']:.1f} GB ({info['percent']}%)")
                continue

            # --- Email Commands ---
            if user_input.lower() == "email":
                print("\nFetching emails...")
                emails = await core.email.get_emails(max_results=15)
                print(f"\nEmails ({len(emails)}):")
                for e in emails:
                    read = "  " if e.is_read else "* "
                    print(f"  {read}{e.sender[:30]:<30} {e.subject[:50]}")
                continue

            if user_input.lower() == "email-unread":
                count = await core.email.get_unread_count()
                print(f"\nUnread emails: {count}")
                continue

            # --- Calendar Commands ---
            if user_input.lower() == "calendar":
                print("\nFetching calendar events...")
                events = await core.calendar.get_events(days_ahead=14)
                print(f"\nUpcoming Events ({len(events)}):")
                for e in events:
                    start = e.start[:16] if e.start else "N/A"
                    print(f"  {start}  {e.title}")
                    if e.location:
                        print(f"              {e.location}")
                continue

            # --- Notes Commands ---
            if user_input.lower().startswith("note "):
                title = user_input[5:].strip()
                print(f"\nCreating note: {title}")
                print("  (Enter content, type 'done' to finish)")
                lines = []
                while True:
                    line = await asyncio.get_event_loop().run_in_executor(
                        None, lambda: input("  > ").strip()
                    )
                    if line.lower() == "done":
                        break
                    lines.append(line)
                content = "\n".join(lines)
                note = await core.notes.create(title=title, content=content)
                print(f"\nNote created: {note.id}")
                continue

            if user_input.lower() == "notes":
                print("\nFetching notes...")
                notes = await core.notes.list_notes()
                print(f"\nNotes ({len(notes)}):")
                for n in notes:
                    pinned = " [PINNED]" if n.is_pinned else ""
                    print(f"  {n.id}: {n.title} ({n.word_count} words){pinned}")
                continue

            if user_input.lower().startswith("note-search "):
                query = user_input[12:].strip()
                notes = await core.notes.search(query)
                print(f"\nSearch Results ({len(notes)}):")
                for n in notes:
                    print(f"  {n.id}: {n.title}")
                continue

            # --- Pomodoro Commands ---
            if user_input.lower() == "pomodoro" or user_input.lower() == "focus":
                print("\nStarting Pomodoro (25 min)...")
                session = await core.pomodoro.start()
                print(f"  Session #{session.id} started")
                print(f"  Duration: {session.duration_minutes} minutes")
                continue

            if user_input.lower() == "pomodoro-stop":
                await core.pomodoro.stop()
                print("\nPomodoro stopped.")
                continue

            if user_input.lower() == "pomodoro-status":
                status = core.pomodoro.get_status()
                if status.get("running"):
                    remaining = status.get("remaining_seconds", 0)
                    mins, secs = divmod(remaining, 60)
                    print(f"\nPomodoro running: {mins}:{secs:02d} remaining")
                else:
                    print("\nPomodoro not running.")
                stats = core.pomodoro.get_stats()
                print(f"  Sessions today: {stats['total_sessions']}")
                print(f"  Total focus: {stats['total_work_hours']}h")
                continue

            # --- Benchmark Commands ---
            if user_input.lower() == "benchmark":
                print("\nRunning benchmark (this may take a minute)...")
                results = await core.benchmark.run_full_benchmark()
                cpu = results.get("cpu", {})
                ram = results.get("ram", {})
                disk = results.get("disk", {})
                print(f"\nBenchmark Results:")
                print(f"  CPU Score:    {cpu.get('score', 0):,.0f} ({cpu.get('duration_ms', 0):.0f}ms)")
                print(f"  RAM Score:    {ram.get('score', 0):,.0f} ({ram.get('duration_ms', 0):.0f}ms)")
                print(f"  Disk Score:   {disk.get('score', 0):,.0f} ({disk.get('duration_ms', 0):.0f}ms)")
                print(f"  Overall:      {results.get('overall_score', 0):,.0f}")
                continue

            # --- Translation Commands ---
            if user_input.lower().startswith("translate "):
                parts = user_input[10:].strip()
                match = re.search(r"(.+?)\s+to\s+(.+)", parts, re.IGNORECASE)
                if match:
                    text = match.group(1).strip()
                    lang = match.group(2).strip()
                    print(f"\nTranslating to {lang}...")
                    result = await core.translator.translate(text, lang)
                    print(f"\n  {result.translated_text}")
                    print(f"  [Detected: {result.source_lang} -> {result.target_lang}]")
                else:
                    print("\nUsage: translate <text> to <language>")
                continue

            # --- Document Parser Commands ---
            if user_input.lower().startswith("parse "):
                file_path = user_input[6:].strip()
                print(f"\nParsing: {file_path}")
                result = await core.doc_parser.parse(file_path)
                print(f"\nType: {result.file_type}, Pages: {result.page_count}, Words: {result.word_count}")
                if result.content:
                    print(f"\n{result.content[:2000]}")
                continue

            # --- Vault Commands ---
            if user_input.lower() == "vault-gen":
                password = core.vault.generate_password()
                print(f"\nGenerated Password: {password}")
                strength = core.vault.check_strength(password)
                print(f"  Strength: {strength['strength']} ({strength['score']}/{strength['max_score']})")
                continue

            if user_input.lower().startswith("vault-search "):
                query = user_input[13:].strip()
                entries = await core.vault.search(query)
                print(f"\nVault Results ({len(entries)}):")
                for e in entries:
                    print(f"  {e.name}: {e.username} ({e.url})")
                continue

            # --- Finance Commands ---
            if user_input.lower().startswith("stock "):
                symbol = user_input[6:].strip().upper()
                print(f"\nFetching stock price for {symbol}...")
                quote = await core.finance.get_stock_price(symbol)
                if quote:
                    arrow = "+" if quote.change >= 0 else ""
                    print(f"\n  {quote.name} ({quote.symbol})")
                    print(f"  Price: ${quote.price:.2f} ({arrow}{quote.change:.2f} / {arrow}{quote.change_percent:.2f}%)")
                else:
                    print(f"\n  Stock not found: {symbol}")
                continue

            if user_input.lower() in ("crypto", "bitcoin", "btc"):
                print("\nFetching crypto prices...")
                for coin in ["bitcoin", "ethereum", "dogecoin"]:
                    quote = await core.finance.get_crypto_price(coin)
                    if quote:
                        arrow = "+" if quote.change_percent >= 0 else ""
                        print(f"  {coin.title()}: ${quote.price:,.2f} ({arrow}{quote.change_percent:.2f}%)")
                continue

            if user_input.lower().startswith("expense "):
                parts = user_input[8:].strip().split(" ", 1)
                if len(parts) >= 2:
                    try:
                        amount = float(parts[0])
                        category = parts[1]
                        expense = await core.finance.add_expense(amount, category)
                        print(f"\nExpense added: ${amount:.2f} for {category}")
                    except ValueError:
                        print("\nUsage: expense <amount> <category>")
                continue

            if user_input.lower() == "expenses":
                summary = await core.finance.get_expense_summary()
                print(f"\nExpense Summary (30 days):")
                print(f"  Total: ${summary['total']:.2f}")
                print(f"  Transactions: {summary['count']}")
                for cat, total in summary.get("by_category", {}).items():
                    print(f"    {cat}: ${total:.2f}")
                continue

            # --- Search Commands ---
            if user_input.lower().startswith("web-search "):
                query = user_input[11:].strip()
                print(f"\nSearching the web for '{query}'...")
                response = await core.web_search.search(query)
                print(f"\nResults ({response.total_results}, {response.search_time_ms:.0f}ms):")
                for r in response.results:
                    print(f"  {r.rank}. {r.title[:60]}")
                    if r.url:
                        print(f"     {r.url[:80]}")
                    if r.snippet:
                        print(f"     {r.snippet[:100]}")
                continue

            if user_input.lower().startswith("find-files "):
                query = user_input[11:].strip()
                print(f"\nSearching for files matching '{query}'...")
                response = await core.file_search.search(query)
                print(f"\nFound {response.total_found} files ({response.search_time_ms:.0f}ms):")
                for r in response.results[:20]:
                    print(f"  {r.name:<40} {r._human_size():>10}  {r.path[:60]}")
                continue

            if user_input.lower() == "find-recent":
                print("\nFinding recently modified files...")
                response = await core.file_search.search_recent(hours=24)
                print(f"\nRecent files ({response.total_found}):")
                for r in response.results[:20]:
                    print(f"  {r.name:<40} {r._human_size():>10}  {r.modified[:19]}")
                continue

            if user_input.lower() == "find-large":
                print("\nFinding large files (>100MB)...")
                response = await core.file_search.search_large_files(min_size_mb=100)
                print(f"\nLarge files ({response.total_found}):")
                for r in response.results[:20]:
                    print(f"  {r.name:<40} {r._human_size():>10}  {r.path[:60]}")
                continue

            # --- News Commands ---
            if user_input.lower() == "news":
                print("\nFetching latest headlines...")
                articles = await core.news_engine.get_headlines(max_results=15)
                print(f"\nTop Headlines ({len(articles)}):")
                for i, a in enumerate(articles[:15], 1):
                    print(f"  {i:>2}. {a.title[:70]}")
                    if a.source:
                        print(f"      Source: {a.source}")
                continue

            if user_input.lower().startswith("news "):
                topic = user_input[5:].strip()
                print(f"\nSearching news for '{topic}'...")
                articles = await core.news_engine.search_news(topic)
                print(f"\nResults ({len(articles)}):")
                for i, a in enumerate(articles[:10], 1):
                    print(f"  {i:>2}. {a.title[:70]}")
                    if a.summary:
                        print(f"      {a.summary[:100]}")
                continue

            # --- Weather Commands ---
            if user_input.lower() == "weather":
                print("\nFetching current weather...")
                weather = await core.weather_engine.get_current("auto")
                print(f"\nWeather for {weather.city}:")
                print(f"  Temperature: {weather.temperature_c}°C ({round(weather.temperature_c * 9/5 + 32, 1)}°F)")
                print(f"  Feels like: {weather.feels_like_c}°C")
                print(f"  Condition: {weather.description}")
                print(f"  Humidity: {weather.humidity}%")
                print(f"  Wind: {weather.wind_speed_kmh} km/h {weather.wind_direction}")
                if weather.sunrise:
                    print(f"  Sunrise: {weather.sunrise}  Sunset: {weather.sunset}")
                continue

            if user_input.lower().startswith("weather "):
                city = user_input[8:].strip()
                print(f"\nFetching weather for {city}...")
                weather = await core.weather_engine.get_current(city)
                print(f"\nWeather for {weather.city}, {weather.country}:")
                print(f"  Temperature: {weather.temperature_c}°C ({round(weather.temperature_c * 9/5 + 32, 1)}°F)")
                print(f"  Feels like: {weather.feels_like_c}°C")
                print(f"  Condition: {weather.description}")
                print(f"  Humidity: {weather.humidity}%")
                print(f"  Wind: {weather.wind_speed_kmh} km/h {weather.wind_direction}")
                if weather.sunrise:
                    print(f"  Sunrise: {weather.sunrise}  Sunset: {weather.sunset}")
                continue

            if user_input.lower().startswith("forecast "):
                city = user_input[9:].strip()
                print(f"\nFetching forecast for {city}...")
                forecasts = await core.weather_engine.get_forecast(city)
                print(f"\n5-Day Forecast for {city}:")
                for f in forecasts:
                    print(f"  {f.date}: {f.temp_low_c}°C - {f.temp_high_c}°C  {f.description}")
                continue

            # --- AI Commands ---
            if user_input.lower().startswith("ai "):
                prompt = user_input[3:].strip()
                print(f"\nAI is thinking...")
                response = await core.ai_hub.complete(prompt)
                print(f"\n{response.text}")
                print(f"\n  [Model: {response.model}, {response.latency_ms:.0f}ms]")
                continue

            if user_input.lower() == "ai-models":
                models = core.ai_hub.list_models()
                print(f"\nAvailable AI Models ({len(models)}):")
                for m in models:
                    status = "READY" if m.is_available else "OFFLINE"
                    print(f"  [{status:>7}] {m.provider}/{m.model_id} - {m.description}")
                stats = core.ai_hub.get_usage_stats()
                print(f"\n  Total requests: {stats['total_requests']}")
                print(f"  Total tokens: {stats['total_tokens']}")
                print(f"  Total cost: ${stats['total_cost']:.4f}")
                continue

            # --- Summarize Commands ---
            if user_input.lower().startswith("summarize "):
                text = user_input[10:].strip()
                print("\nSummarizing...")
                result = await core.summarizer.summarize(text)
                print(f"\nSummary:")
                print(f"  {result.summary}")
                if result.key_points:
                    print(f"\nKey Points:")
                    for p in result.key_points:
                        print(f"  - {p}")
                if result.action_items:
                    print(f"\nAction Items:")
                    for a in result.action_items:
                        print(f"  [ ] {a}")
                print(f"\n  Sentiment: {result.sentiment}")
                print(f"  Topics: {', '.join(result.topics) if result.topics else 'N/A'}")
                print(f"  Compression: {result.compression_ratio:.0%}")
                continue

            # --- Smart Automation ---
            if user_input.lower() == "routines":
                routines = core.smart_auto.get_routines()
                print(f"\nSmart Routines ({len(routines)}):")
                for r in routines:
                    status = "ON" if r.enabled else "OFF"
                    last = r.last_run[:16] if r.last_run else "Never"
                    print(f"  [{status}] {r.name}")
                    print(f"      {r.description}")
                    print(f"      Runs: {r.run_count}  Last: {last}")
                    if r.tags:
                        print(f"      Tags: {', '.join(r.tags)}")
                continue

            if user_input.lower().startswith("run "):
                routine_name = user_input[4:].strip()
                # Find routine by name
                found = None
                for r in core.smart_auto.get_routines():
                    if routine_name.lower() in r.name.lower():
                        found = r
                        break
                if found:
                    print(f"\nExecuting routine: {found.name}...")
                    result = await core.smart_auto.execute_routine(found.id)
                    print(f"  Status: {result.get('status', 'unknown')}")
                    for r in result.get("results", []):
                        print(f"  - {r.get('type', '')}: {r.get('status', '')}")
                else:
                    print(f"\nRoutine not found: {routine_name}")
                continue

            # Process as HEXA command
            print("\nProcessing...")
            response = await core.process_input(user_input)
            reply = response.get("reply", "No response generated.")
            print(f"\nHEXA: {reply}")

            intent = response.get("intent", {})
            if intent.get("type") != "unknown":
                print(f"  [Intent: {intent.get('type')} ({intent.get('confidence', 0):.0%})]")

            if voice_mode_enabled and core.voice_engine:
                status = core.voice_engine.get_status()
                if status.get("tts_available"):
                    await core.voice_engine.speak(reply)

        except EOFError:
            break
        except Exception as e:
            print(f"\nError: {e}")


def print_help():
    """Print help information."""
    print("""
HEXA OS Commands:
  help              Show this help message
  status            Show HEXA OS status
  system            Show system metrics
  agents            Show agent status
  memory            Show memory statistics
  voice             Toggle voice output mode

Network & WiFi:
  scan-network      Scan nearby network devices
  scan-wifi         Scan available WiFi networks
  wifi-info         Show current WiFi connection info
  hotspot           Start mobile hotspot
  hotspot-stop      Stop mobile hotspot
  hotspot-status    Show hotspot status

Web Dashboard:
  web               Launch web dashboard (http://127.0.0.1:8420)
  dashboard         Alias for 'web'
  ui                Alias for 'web'

GitHub:
  gh-repos          List your GitHub repositories
  gh-search <q>     Search GitHub for repositories
  gh-issues <repo>  List issues in a repository
  gh-commits <repo> Show recent commits
  gh-notifications  Show GitHub notifications

News & Weather:
  news              Get latest headlines
  news <topic>      Search news by topic
  weather           Get current weather
  weather <city>    Get weather for a city
  forecast <city>   Get 5-day forecast

AI & Automation:
  ai <prompt>       Ask AI anything
  ai-models         List available AI models
  summarize <text>  Summarize text
  routines          Show smart automation routines
  run <routine>     Execute a routine

Apps & Process:
  launch <app>      Launch an application
  apps-search <q>   Search for installed apps
  recent-apps       Show recently launched apps
  processes         Show running processes

Search:
  web-search <q>    Search the internet
  find-files <q>    Deep file search
  find-recent       Find recently modified files
  find-large        Find large files

Terminal:
  cmd <command>     Execute a terminal command
  cmd-history       Show command history

Clipboard:
  clip              Show current clipboard content
  clip-history      Show clipboard history
  clip-copy <text>  Copy text to clipboard

Calculator:
  calc <expr>       Calculate mathematical expression
  convert <v> <f> <t>  Convert units

Screenshot:
  screenshot        Take a screenshot
  screenshot-ocr    Screenshot + extract text (OCR)

System:
  clean             Clean temp files, cache, recycle bin
  disk              Show disk usage
  benchmark         Run full system benchmark

Email:
  email             Show recent emails
  email-unread      Show unread email count

Calendar:
  calendar          Show upcoming calendar events

Notes:
  note <title>      Create a new note
  notes             List all notes
  note-search <q>   Search notes

Pomodoro:
  pomodoro          Start a 25-min focus timer
  pomodoro-stop     Stop the timer
  pomodoro-status   Show timer status

Translation:
  translate <text> to <lang>  Translate text

Documents:
  parse <file>      Parse PDF/DOCX/XLSX file

Password Vault:
  vault-gen         Generate a strong password
  vault-search <q>  Search vault entries

Finance:
  stock <symbol>    Get stock price
  crypto            Get crypto prices
  expense <amt> <cat>  Log an expense
  expenses          Show expense summary

Natural Language Commands:
  "Open Chrome"                    Launch an application
  "What's my system status?"       Get system information
  "Scan my network"                Discover nearby devices
  "Show WiFi networks"             List available WiFi
  "Start a hotspot"                Create mobile hotspot
  "Show my GitHub repos"           List GitHub repositories
  "Search GitHub for python"       Search GitHub
  "Search the web for..."          Internet search
  "Find files named..."            Deep file search
  "Run dir in terminal"            Execute terminal command
  "Copy this to clipboard"         Copy text to clipboard
  "What's 15% of 2340?"            Calculate expression
  "Convert 100 km to miles"        Unit conversion
  "Take a screenshot"              Screen capture
  "Clean my system"                System cleanup
  "Show my emails"                 List emails
  "What's on my calendar?"         Show events
  "Take a note about..."           Create a note
  "Start a pomodoro"               Focus timer
  "Benchmark my system"            Performance test
  "Translate hello to Spanish"     Translation
  "What's the price of AAPL?"      Stock price
  "Continue my work"               Restore previous workspace
  "Optimize my system"             Run system optimization
  "Write a Python function..."     Generate code
  "Set a reminder for..."          Create a reminder
    """)


if __name__ == "__main__":
    asyncio.run(main())

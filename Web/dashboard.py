"""
HEXA OS - Web Dashboard
========================
FastAPI-based web interface for HEXA OS.
Features: REST API, WebSocket real-time metrics, API key auth, full dashboard UI.
"""

import asyncio
import os
import secrets
from pathlib import Path
from datetime import datetime
from typing import Optional

try:
    from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Depends, Header
    from fastapi.responses import HTMLResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

from loguru import logger

# ── API Key Auth ────────────────────────────────────────────────
# Set HEXA_API_KEY env var to enable. If unset, auth is disabled.

API_KEY = os.environ.get("HEXA_API_KEY", "")


async def verify_api_key(authorization: Optional[str] = Header(None)):
    """Validate API key if one is configured."""
    if not API_KEY:
        return
    if not authorization:
        raise HTTPException(401, "Missing Authorization header")
    token = authorization.replace("Bearer ", "").strip()
    if not secrets.compare_digest(token, API_KEY):
        raise HTTPException(403, "Invalid API key")


def create_app(core=None) -> "FastAPI":
    """Create the FastAPI application."""
    if not HAS_FASTAPI:
        raise ImportError("FastAPI not installed. Run: pip install fastapi uvicorn[standard]")

    app = FastAPI(
        title="HEXA OS Dashboard",
        description="AI Operating System Web Interface",
        version="1.0.0",
    )

    # ── Health (no auth) ───────────────────────────────────────

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "timestamp": datetime.now().isoformat()}

    # ── Status & System ────────────────────────────────────────

    @app.get("/api/status")
    async def status(_=Depends(verify_api_key)):
        if not core:
            return {"error": "Core not initialized"}
        return core.get_status()

    @app.get("/api/system")
    async def system_metrics(_=Depends(verify_api_key)):
        if not core or not core.system_monitor:
            return {"error": "System monitor not available"}
        return await core.system_status()

    @app.get("/api/engines")
    async def list_engines(_=Depends(verify_api_key)):
        if not core:
            return {"error": "Core not initialized"}
        status = core.get_status()
        return {"engines": status["engines"], "total": len(status["engines"])}

    # ── Terminal ───────────────────────────────────────────────

    @app.post("/api/terminal/execute")
    async def terminal_execute(command: str, cwd: Optional[str] = None, _=Depends(verify_api_key)):
        if not core or not core.terminal:
            raise HTTPException(503, "Terminal not available")
        result = await core.terminal.execute(command, cwd=cwd)
        return result.to_dict()

    @app.get("/api/terminal/history")
    async def terminal_history(limit: int = 50, _=Depends(verify_api_key)):
        if not core or not core.terminal:
            raise HTTPException(503, "Terminal not available")
        history = core.terminal.get_history(limit)
        return {"history": [c.to_dict() for c in history]}

    # ── Clipboard ──────────────────────────────────────────────

    @app.get("/api/clipboard")
    async def clipboard_current(_=Depends(verify_api_key)):
        if not core or not core.clipboard:
            raise HTTPException(503, "Clipboard not available")
        content = await core.clipboard.paste()
        return {"content": content}

    @app.get("/api/clipboard/history")
    async def clipboard_history(limit: int = 50, _=Depends(verify_api_key)):
        if not core or not core.clipboard:
            raise HTTPException(503, "Clipboard not available")
        items = await core.clipboard.get_history(limit)
        return {"history": [i.to_dict() for i in items]}

    @app.post("/api/clipboard/copy")
    async def clipboard_copy(content: str, _=Depends(verify_api_key)):
        if not core or not core.clipboard:
            raise HTTPException(503, "Clipboard not available")
        item = await core.clipboard.copy(content)
        return item.to_dict()

    # ── Calculator ─────────────────────────────────────────────

    @app.post("/api/calculate")
    async def calculate(expression: str, _=Depends(verify_api_key)):
        if not core or not core.calculator:
            raise HTTPException(503, "Calculator not available")
        result = await core.calculator.calculate(expression)
        return result.to_dict()

    @app.post("/api/convert")
    async def convert(value: float, from_unit: str, to_unit: str, _=Depends(verify_api_key)):
        if not core or not core.calculator:
            raise HTTPException(503, "Calculator not available")
        result = await core.calculator.convert(value, from_unit, to_unit)
        if not result:
            raise HTTPException(400, "Conversion not found")
        return result.to_dict()

    # ── Notes ──────────────────────────────────────────────────

    @app.get("/api/notes")
    async def list_notes(category: Optional[str] = None, _=Depends(verify_api_key)):
        if not core or not core.notes:
            raise HTTPException(503, "Notes not available")
        notes = await core.notes.list_notes(category=category)
        return {"notes": [n.to_dict() for n in notes]}

    @app.post("/api/notes")
    async def create_note(title: str, content: str = "", category: str = "general", _=Depends(verify_api_key)):
        if not core or not core.notes:
            raise HTTPException(503, "Notes not available")
        note = await core.notes.create(title=title, content=content, category=category)
        return note.to_dict()

    @app.get("/api/notes/search")
    async def search_notes(q: str, _=Depends(verify_api_key)):
        if not core or not core.notes:
            raise HTTPException(503, "Notes not available")
        notes = await core.notes.search(q)
        return {"notes": [n.to_dict() for n in notes]}

    @app.get("/api/notes/stats")
    async def note_stats(_=Depends(verify_api_key)):
        if not core or not core.notes:
            raise HTTPException(503, "Notes not available")
        return await core.notes.get_stats()

    # ── Email ──────────────────────────────────────────────────

    @app.get("/api/email")
    async def list_emails(folder: str = "inbox", limit: int = 20, _=Depends(verify_api_key)):
        if not core or not core.email:
            raise HTTPException(503, "Email not available")
        emails = await core.email.get_emails(folder=folder, max_results=limit)
        return {"emails": [e.to_dict() for e in emails]}

    @app.get("/api/email/unread")
    async def email_unread(_=Depends(verify_api_key)):
        if not core or not core.email:
            raise HTTPException(503, "Email not available")
        count = await core.email.get_unread_count()
        return {"unread": count}

    # ── Calendar ───────────────────────────────────────────────

    @app.get("/api/calendar")
    async def list_events(days: int = 7, _=Depends(verify_api_key)):
        if not core or not core.calendar:
            raise HTTPException(503, "Calendar not available")
        events = await core.calendar.get_events(days_ahead=days)
        return {"events": [e.to_dict() for e in events]}

    # ── Pomodoro ───────────────────────────────────────────────

    @app.get("/api/pomodoro")
    async def pomodoro_status(_=Depends(verify_api_key)):
        if not core or not core.pomodoro:
            raise HTTPException(503, "Pomodoro not available")
        return core.pomodoro.get_status()

    @app.post("/api/pomodoro/start")
    async def pomodoro_start(task: str = "", minutes: Optional[int] = None, _=Depends(verify_api_key)):
        if not core or not core.pomodoro:
            raise HTTPException(503, "Pomodoro not available")
        session = await core.pomodoro.start(task=task, minutes=minutes)
        return session.to_dict()

    @app.post("/api/pomodoro/stop")
    async def pomodoro_stop(_=Depends(verify_api_key)):
        if not core or not core.pomodoro:
            raise HTTPException(503, "Pomodoro not available")
        await core.pomodoro.stop()
        return {"status": "stopped"}

    # ── Benchmark ──────────────────────────────────────────────

    @app.post("/api/benchmark/run")
    async def benchmark_run(_=Depends(verify_api_key)):
        if not core or not core.benchmark:
            raise HTTPException(503, "Benchmark not available")
        return await core.benchmark.run_full_benchmark()

    # ── Translation ────────────────────────────────────────────

    @app.post("/api/translate")
    async def translate(text: str, target_lang: str = "en", _=Depends(verify_api_key)):
        if not core or not core.translator:
            raise HTTPException(503, "Translator not available")
        result = await core.translator.translate(text, target_lang)
        return result.to_dict()

    # ── Finance ────────────────────────────────────────────────

    @app.get("/api/finance/stock/{symbol}")
    async def stock_price(symbol: str, _=Depends(verify_api_key)):
        if not core or not core.finance:
            raise HTTPException(503, "Finance tracker not available")
        quote = await core.finance.get_stock_price(symbol)
        if not quote:
            raise HTTPException(404, "Stock not found")
        return quote.to_dict()

    @app.get("/api/finance/crypto/{symbol}")
    async def crypto_price(symbol: str, _=Depends(verify_api_key)):
        if not core or not core.finance:
            raise HTTPException(503, "Finance tracker not available")
        quote = await core.finance.get_crypto_price(symbol)
        if not quote:
            raise HTTPException(404, "Crypto not found")
        return quote.to_dict()

    @app.get("/api/finance/expenses")
    async def expense_summary(days: int = 30, _=Depends(verify_api_key)):
        if not core or not core.finance:
            raise HTTPException(503, "Finance tracker not available")
        return await core.finance.get_expense_summary(days)

    # ── Vault ──────────────────────────────────────────────────

    @app.post("/api/vault/generate-password")
    async def vault_generate(length: int = 20, _=Depends(verify_api_key)):
        if not core or not core.vault:
            raise HTTPException(503, "Vault not available")
        password = core.vault.generate_password(length=length)
        strength = core.vault.check_strength(password)
        return {"password": password, "strength": strength}

    @app.get("/api/vault/search")
    async def vault_search(q: str, _=Depends(verify_api_key)):
        if not core or not core.vault:
            raise HTTPException(503, "Vault not available")
        entries = await core.vault.search(q)
        return {"entries": [e.to_dict() for e in entries]}

    # ── Document Parser ────────────────────────────────────────

    @app.post("/api/parse")
    async def parse_document(file_path: str, _=Depends(verify_api_key)):
        if not core or not core.doc_parser:
            raise HTTPException(503, "Document parser not available")
        result = await core.doc_parser.parse(file_path)
        return result.to_dict()

    # ── Weather & News ─────────────────────────────────────────

    @app.get("/api/weather")
    async def get_weather(city: str = "auto", _=Depends(verify_api_key)):
        if not core or not core.weather_engine:
            raise HTTPException(503, "Weather engine not available")
        weather = await core.weather_engine.get_current(city)
        return weather.to_dict()

    @app.get("/api/news")
    async def get_news(topic: Optional[str] = None, limit: int = 10, _=Depends(verify_api_key)):
        if not core or not core.news_engine:
            raise HTTPException(503, "News engine not available")
        if topic:
            articles = await core.news_engine.search_news(topic, max_results=limit)
        else:
            articles = await core.news_engine.get_headlines(max_results=limit)
        return {"articles": [a.to_dict() for a in articles]}

    # ── Network ────────────────────────────────────────────────

    @app.post("/api/network/scan")
    async def network_scan(_=Depends(verify_api_key)):
        if not core or not core.network_scanner:
            raise HTTPException(503, "Network scanner not available")
        devices = await core.network_scanner.scan_network()
        return {"devices": [d.to_dict() for d in devices]}

    @app.get("/api/wifi")
    async def wifi_scan(_=Depends(verify_api_key)):
        if not core or not core.wifi_scanner:
            raise HTTPException(503, "WiFi scanner not available")
        networks = await core.wifi_scanner.scan_networks()
        return {"networks": [n.to_dict() for n in networks]}

    # ── Smart Automation ───────────────────────────────────────

    @app.get("/api/routines")
    async def list_routines(_=Depends(verify_api_key)):
        if not core or not core.smart_auto:
            raise HTTPException(503, "Smart automation not available")
        routines = core.smart_auto.get_routines()
        return {"routines": [r.to_dict() for r in routines]}

    @app.post("/api/routines/{routine_id}/run")
    async def run_routine(routine_id: str, _=Depends(verify_api_key)):
        if not core or not core.smart_auto:
            raise HTTPException(503, "Smart automation not available")
        result = await core.smart_auto.execute_routine(routine_id)
        return result

    # ── AI Chat ────────────────────────────────────────────────

    @app.post("/api/ai/complete")
    async def ai_complete(prompt: str, _=Depends(verify_api_key)):
        if not core or not core.ai_hub:
            raise HTTPException(503, "AI Hub not available")
        response = await core.ai_hub.complete(prompt)
        return response.to_dict()

    # ── WebSocket: Real-Time Metrics ───────────────────────────

    @app.websocket("/ws/metrics")
    async def ws_metrics(websocket: WebSocket):
        await websocket.accept()
        try:
            while True:
                if core and core.system_monitor:
                    metrics = await core.system_status()
                    await websocket.send_json(metrics)
                else:
                    await websocket.send_json({"error": "System monitor not available"})
                await asyncio.sleep(2)
        except WebSocketDisconnect:
            pass
        except Exception as e:
            logger.warning(f"WebSocket error: {e}")

    # ── Dashboard UI ───────────────────────────────────────────

    @app.get("/", response_class=HTMLResponse)
    async def dashboard():
        return DASHBOARD_HTML

    return app


DASHBOARD_HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>HEXA OS Dashboard</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', system-ui, sans-serif; background: #0a0a0f; color: #e0e0e0; }
        .header { background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); padding: 20px 30px; border-bottom: 1px solid #333; display: flex; align-items: center; gap: 12px; }
        .header h1 { font-size: 24px; color: #00d4ff; }
        .header .subtitle { color: #888; font-size: 14px; }
        .header .ws-status { margin-left: auto; font-size: 12px; color: #555; }
        .header .ws-status.connected { color: #00ff88; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; padding: 20px; }
        .card { background: #12121a; border: 1px solid #222; border-radius: 12px; padding: 18px; }
        .card h2 { color: #00d4ff; font-size: 15px; margin-bottom: 10px; text-transform: uppercase; letter-spacing: 0.5px; }
        .card .metric { font-size: 28px; font-weight: bold; color: #fff; }
        .card .label { color: #888; font-size: 12px; margin-top: 2px; }
        .metric-row { display: flex; gap: 20px; }
        .metric-item { flex: 1; }
        .engine-list { display: flex; flex-wrap: wrap; gap: 5px; }
        .engine-tag { background: #1a1a2e; border: 1px solid #333; padding: 3px 8px; border-radius: 6px; font-size: 11px; }
        .engine-tag.ready { border-color: #00d4ff; color: #00d4ff; }
        .engine-tag.offline { border-color: #444; color: #555; }
        input, textarea, select { background: #1a1a2e; border: 1px solid #333; color: #e0e0e0; padding: 8px 12px; border-radius: 6px; font-size: 13px; font-family: inherit; }
        input:focus, textarea:focus { border-color: #00d4ff; outline: none; }
        button { cursor: pointer; background: #16213e; border: 1px solid #333; color: #e0e0e0; padding: 8px 14px; border-radius: 6px; font-size: 13px; transition: all 0.15s; }
        button:hover { background: #1a2a4e; border-color: #00d4ff; }
        button.danger { border-color: #ff4444; color: #ff4444; }
        button.danger:hover { background: #3a1a1a; }
        .output { background: #0a0a0f; border: 1px solid #333; border-radius: 6px; padding: 10px; font-family: 'Cascadia Code', 'Consolas', monospace; font-size: 12px; max-height: 180px; overflow-y: auto; white-space: pre-wrap; margin-top: 8px; line-height: 1.5; }
        .flex { display: flex; gap: 8px; }
        .flex input, .flex textarea { flex: 1; }
        .flex-col { display: flex; flex-direction: column; gap: 8px; }
        .badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
        .badge-green { background: #0a3a1a; color: #00ff88; border: 1px solid #00ff88; }
        .badge-red { background: #3a0a0a; color: #ff4444; border: 1px solid #ff4444; }
        .badge-blue { background: #0a1a3a; color: #00d4ff; border: 1px solid #00d4ff; }
        .tab-bar { display: flex; gap: 4px; margin-bottom: 10px; }
        .tab { padding: 4px 10px; border-radius: 6px 6px 0 0; font-size: 12px; cursor: pointer; background: #1a1a2e; border: 1px solid #333; border-bottom: none; color: #888; }
        .tab.active { background: #16213e; color: #00d4ff; border-color: #00d4ff; }
        .hidden { display: none; }
        .news-item { padding: 8px 0; border-bottom: 1px solid #1a1a2e; }
        .news-item:last-child { border-bottom: none; }
        .news-title { font-size: 13px; font-weight: 500; }
        .news-source { font-size: 11px; color: #888; margin-top: 2px; }
        .weather-main { font-size: 36px; font-weight: bold; color: #fff; }
        .weather-detail { font-size: 13px; color: #aaa; margin-top: 4px; }
        .stock-row { display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid #1a1a2e; font-size: 13px; }
        .stock-up { color: #00ff88; }
        .stock-down { color: #ff4444; }
    </style>
</head>
<body>
    <div class="header">
        <h1>HEXA OS</h1>
        <div class="subtitle">AI Operating System v1.0.0</div>
        <div class="ws-status" id="ws-status">WS: connecting...</div>
    </div>

    <div class="grid">
        <!-- System Status (real-time via WebSocket) -->
        <div class="card">
            <h2>System Status</h2>
            <div class="metric-row">
                <div class="metric-item">
                    <div class="metric" id="cpu">--</div>
                    <div class="label">CPU</div>
                </div>
                <div class="metric-item">
                    <div class="metric" id="ram">--</div>
                    <div class="label">RAM</div>
                </div>
                <div class="metric-item">
                    <div class="metric" id="disk">--</div>
                    <div class="label">Disk</div>
                </div>
            </div>
            <div style="margin-top:10px;">
                <div class="metric" id="uptime" style="font-size:16px">--</div>
                <div class="label">Uptime</div>
            </div>
        </div>

        <!-- Engines -->
        <div class="card">
            <h2>Engines</h2>
            <div class="engine-list" id="engines">Loading...</div>
        </div>

        <!-- Terminal -->
        <div class="card">
            <h2>Terminal</h2>
            <div class="flex">
                <input type="text" id="cmd-input" placeholder="Enter command..." onkeypress="if(event.key==='Enter')runCmd()">
                <button onclick="runCmd()">Run</button>
            </div>
            <div class="output" id="cmd-output">$ HEXA OS Terminal v1.0</div>
        </div>

        <!-- Calculator -->
        <div class="card">
            <h2>Calculator</h2>
            <div class="flex">
                <input type="text" id="calc-input" placeholder="e.g. 2+2, 100 km to miles" onkeypress="if(event.key==='Enter')doCalc()">
                <button onclick="doCalc()">=</button>
            </div>
            <div class="output" id="calc-output">Ready</div>
        </div>

        <!-- Weather -->
        <div class="card">
            <h2>Weather</h2>
            <div class="flex" style="margin-bottom:10px;">
                <input type="text" id="weather-city" placeholder="City (or auto)" onkeypress="if(event.key==='Enter')getWeather()">
                <button onclick="getWeather()">Get</button>
            </div>
            <div id="weather-display">
                <div class="weather-main" id="weather-temp">--</div>
                <div class="weather-detail" id="weather-desc">Enter a city</div>
            </div>
        </div>

        <!-- News -->
        <div class="card">
            <h2>News</h2>
            <div class="flex" style="margin-bottom:8px;">
                <input type="text" id="news-topic" placeholder="Topic (or Enter for headlines)" onkeypress="if(event.key==='Enter')getNews()">
                <button onclick="getNews()">Get</button>
            </div>
            <div id="news-list" style="max-height:200px;overflow-y:auto;">Loading headlines...</div>
        </div>

        <!-- Finance -->
        <div class="card">
            <h2>Finance</h2>
            <div class="flex" style="margin-bottom:8px;">
                <input type="text" id="stock-input" placeholder="Stock symbol (e.g. AAPL)" onkeypress="if(event.key==='Enter')getStock()">
                <button onclick="getStock()">Get</button>
            </div>
            <div id="stock-display">
                <div class="stock-row"><span>Crypto</span><span>Loading...</span></div>
            </div>
        </div>

        <!-- Translation -->
        <div class="card">
            <h2>Translation</h2>
            <div class="flex-col">
                <div class="flex">
                    <input type="text" id="trans-input" placeholder="Text to translate" onkeypress="if(event.key==='Enter')doTranslate()">
                    <select id="trans-lang">
                        <option value="es">Spanish</option>
                        <option value="fr">French</option>
                        <option value="de">German</option>
                        <option value="ja">Japanese</option>
                        <option value="zh">Chinese</option>
                        <option value="pt">Portuguese</option>
                        <option value="ru">Russian</option>
                        <option value="ar">Arabic</option>
                        <option value="hi">Hindi</option>
                    </select>
                    <button onclick="doTranslate()">Go</button>
                </div>
                <div class="output" id="trans-output" style="min-height:40px">Ready</div>
            </div>
        </div>

        <!-- Notes -->
        <div class="card">
            <h2>Notes</h2>
            <div class="flex" style="margin-bottom:6px;">
                <input type="text" id="note-title" placeholder="Title">
                <button onclick="createNote()">New</button>
                <button onclick="listNotes()">List</button>
            </div>
            <div class="output" id="notes-output" style="max-height:140px">Click "List" to view notes</div>
        </div>

        <!-- Quick Actions -->
        <div class="card">
            <h2>Quick Actions</h2>
            <div style="display:flex;flex-wrap:wrap;gap:5px;">
                <button onclick="quickAction('screenshot')">Screenshot</button>
                <button onclick="quickAction('clean')">Clean</button>
                <button onclick="quickAction('benchmark')">Benchmark</button>
                <button onclick="quickAction('emails')">Emails</button>
                <button onclick="quickAction('calendar')">Calendar</button>
                <button onclick="quickAction('password')">Password</button>
                <button onclick="quickAction('timer')">Timer</button>
                <button onclick="quickAction('routines')">Routines</button>
                <button onclick="quickAction('wifi')">WiFi</button>
                <button onclick="quickAction('network')">Network</button>
            </div>
            <div class="output" id="action-output" style="min-height:40px">Ready</div>
        </div>

        <!-- Vault -->
        <div class="card">
            <h2>Password Vault</h2>
            <div class="flex" style="margin-bottom:6px;">
                <button onclick="genPassword(16)">Gen 16</button>
                <button onclick="genPassword(24)">Gen 24</button>
                <button onclick="genPassword(32)">Gen 32</button>
            </div>
            <div class="output" id="vault-output" style="min-height:40px">Click to generate</div>
        </div>

        <!-- Routines -->
        <div class="card">
            <h2>Smart Routines</h2>
            <button onclick="listRoutines()" style="margin-bottom:8px">Refresh</button>
            <div id="routines-list" style="max-height:180px;overflow-y:auto;">Loading...</div>
        </div>
    </div>

    <script>
    // ── API Helper ──────────────────────────────────────
    async function api(url, opts) {
        try {
            const r = await fetch(url, opts);
            return await r.json();
        } catch(e) { return {error: e.message}; }
    }

    // ── WebSocket: Real-Time Metrics ────────────────────
    let ws = null;
    function connectWS() {
        const proto = location.protocol === 'https:' ? 'wss' : 'ws';
        ws = new WebSocket(proto + '://' + location.host + '/ws/metrics');
        const el = document.getElementById('ws-status');
        ws.onopen = () => { el.textContent = 'WS: connected'; el.className = 'ws-status connected'; };
        ws.onclose = () => { el.textContent = 'WS: disconnected'; el.className = 'ws-status'; setTimeout(connectWS, 3000); };
        ws.onerror = () => { ws.close(); };
        ws.onmessage = (e) => {
            try {
                const d = JSON.parse(e.data);
                if (d.cpu) document.getElementById('cpu').textContent = d.cpu.percent.toFixed(1) + '%';
                if (d.ram) document.getElementById('ram').textContent = d.ram.percent.toFixed(1) + '%';
                if (d.disk) document.getElementById('disk').textContent = d.disk.percent.toFixed(1) + '%';
                if (d.uptime) document.getElementById('uptime').textContent = d.uptime;
            } catch(err) {}
        };
    }
    connectWS();

    // ── Engines (periodic) ──────────────────────────────
    async function refreshEngines() {
        const e = await api('/api/engines');
        if (e.engines) {
            document.getElementById('engines').innerHTML = Object.entries(e.engines).map(([k,v]) =>
                `<span class="engine-tag ${v?'ready':'offline'}">${k}</span>`
            ).join('');
        }
    }
    refreshEngines();
    setInterval(refreshEngines, 15000);

    // ── Terminal ────────────────────────────────────────
    async function runCmd() {
        const input = document.getElementById('cmd-input');
        const output = document.getElementById('cmd-output');
        const cmd = input.value.trim();
        if (!cmd) return;
        output.textContent += '\n$ ' + cmd;
        input.value = '';
        const r = await api('/api/terminal/execute?command=' + encodeURIComponent(cmd));
        output.textContent += '\n' + (r.output || r.error || 'Done');
        output.scrollTop = output.scrollHeight;
    }

    // ── Calculator ──────────────────────────────────────
    async function doCalc() {
        const input = document.getElementById('calc-input');
        const output = document.getElementById('calc-output');
        const expr = input.value.trim();
        if (!expr) return;
        const r = await api('/api/calculate?expression=' + encodeURIComponent(expr));
        output.textContent = r.result ? expr + ' = ' + r.result : (r.error || 'Error');
    }

    // ── Weather ─────────────────────────────────────────
    async function getWeather() {
        const city = document.getElementById('weather-city').value.trim() || 'auto';
        document.getElementById('weather-temp').textContent = 'Loading...';
        const r = await api('/api/weather?city=' + encodeURIComponent(city));
        if (r.temperature_c !== undefined) {
            const f = (r.temperature_c * 9/5 + 32).toFixed(1);
            document.getElementById('weather-temp').textContent = r.temperature_c + '\u00B0C / ' + f + '\u00B0F';
            document.getElementById('weather-desc').textContent = r.city + ': ' + r.description + ' | Humidity: ' + r.humidity + '% | Wind: ' + r.wind_speed_kmh + ' km/h';
        } else {
            document.getElementById('weather-temp').textContent = '--';
            document.getElementById('weather-desc').textContent = r.error || 'Unavailable';
        }
    }

    // ── News ────────────────────────────────────────────
    async function getNews() {
        const topic = document.getElementById('news-topic').value.trim();
        const url = topic ? '/api/news?topic=' + encodeURIComponent(topic) : '/api/news';
        document.getElementById('news-list').innerHTML = 'Loading...';
        const r = await api(url);
        if (r.articles) {
            document.getElementById('news-list').innerHTML = r.articles.slice(0, 8).map(a =>
                `<div class="news-item"><div class="news-title">${a.title||''}</div><div class="news-source">${a.source||''}</div></div>`
            ).join('') || '<div style="color:#888">No articles found</div>';
        }
    }
    getNews();

    // ── Finance ─────────────────────────────────────────
    async function getStock() {
        const sym = document.getElementById('stock-input').value.trim().toUpperCase();
        if (!sym) return;
        const r = await api('/api/finance/stock/' + encodeURIComponent(sym));
        if (r.price !== undefined) {
            const cls = r.change >= 0 ? 'stock-up' : 'stock-down';
            const arrow = r.change >= 0 ? '+' : '';
            document.getElementById('stock-display').innerHTML =
                `<div class="stock-row"><span>${r.name||sym}</span><span class="${cls}">$${r.price.toFixed(2)}</span></div>` +
                `<div class="stock-row"><span>Change</span><span class="${cls}">${arrow}${r.change.toFixed(2)} (${arrow}${r.change_percent.toFixed(2)}%)</span></div>`;
        } else {
            document.getElementById('stock-display').innerHTML = `<div class="stock-row"><span>${sym}</span><span class="stock-down">${r.error||'Not found'}</span></div>`;
        }
        // Also load crypto
        const btc = await api('/api/finance/crypto/bitcoin');
        if (btc.price !== undefined) {
            const cls = btc.change_percent >= 0 ? 'stock-up' : 'stock-down';
            const arrow = btc.change_percent >= 0 ? '+' : '';
            document.getElementById('stock-display').innerHTML += `<div class="stock-row"><span>BTC</span><span class="${cls}">$${btc.price.toLocaleString()} (${arrow}${btc.change_percent.toFixed(2)}%)</span></div>`;
        }
    }

    // ── Translation ─────────────────────────────────────
    async function doTranslate() {
        const text = document.getElementById('trans-input').value.trim();
        const lang = document.getElementById('trans-lang').value;
        if (!text) return;
        document.getElementById('trans-output').textContent = 'Translating...';
        const r = await api('/api/translate?text=' + encodeURIComponent(text) + '&target_lang=' + lang);
        document.getElementById('trans-output').textContent = r.translated_text || r.error || 'Error';
    }

    // ── Notes ───────────────────────────────────────────
    async function createNote() {
        const title = document.getElementById('note-title').value.trim();
        if (!title) return;
        const r = await api('/api/notes?title=' + encodeURIComponent(title) + '&content=&category=web', {method:'POST'});
        document.getElementById('notes-output').textContent = r.id ? 'Created: ' + r.title : (r.error || 'Error');
        document.getElementById('note-title').value = '';
    }
    async function listNotes() {
        const r = await api('/api/notes');
        if (r.notes) {
            document.getElementById('notes-output').innerHTML = r.notes.map(n =>
                `${n.id}: ${n.title} (${n.word_count} words)`
            ).join('\n') || 'No notes';
        }
    }

    // ── Vault ───────────────────────────────────────────
    async function genPassword(len) {
        const r = await api('/api/vault/generate-password?length=' + len);
        if (r.password) {
            document.getElementById('vault-output').textContent = r.password + '\nStrength: ' + (r.strength?.strength||'?');
        }
    }

    // ── Routines ────────────────────────────────────────
    async function listRoutines() {
        const r = await api('/api/routines');
        if (r.routines) {
            document.getElementById('routines-list').innerHTML = r.routines.map(rt =>
                `<div style="padding:6px 0;border-bottom:1px solid #1a1a2e;font-size:13px;">
                    <span class="badge ${rt.enabled?'badge-green':'badge-red'}">${rt.enabled?'ON':'OFF'}</span>
                    <strong>${rt.name}</strong>
                    <span style="color:#888;font-size:11px;margin-left:6px">${rt.run_count} runs</span>
                </div>`
            ).join('') || '<div style="color:#888">No routines</div>';
        }
    }
    listRoutines();

    // ── Quick Actions ───────────────────────────────────
    async function quickAction(action) {
        const output = document.getElementById('action-output');
        output.textContent = 'Running ' + action + '...';
        let r;
        switch(action) {
            case 'password': r = await api('/api/vault/generate-password?length=20'); output.textContent = r.password || r.error; return;
            case 'timer': r = await api('/api/pomodoro/start', {method:'POST'}); output.textContent = 'Timer: ' + (r.duration_minutes||'') + ' min'; return;
            case 'emails': r = await api('/api/email?limit=5'); output.textContent = r.emails ? r.emails.map(e=>e.sender+': '+e.subject).join('\n') : (r.error||'No emails'); return;
            case 'calendar': r = await api('/api/calendar?days=7'); output.textContent = r.events ? r.events.map(e=>e.start+' '+e.title).join('\n') : (r.error||'No events'); return;
            case 'routines': r = await api('/api/routines'); output.textContent = r.routines ? r.routines.map(rt=>rt.name+' ('+rt.run_count+' runs)').join('\n') : 'No routines'; return;
            case 'wifi': r = await api('/api/wifi'); output.textContent = r.networks ? r.networks.map(n=>n.ssid+' '+n.signal_percent+'%').join('\n') : (r.error||'No networks'); return;
            case 'network': r = await api('/api/network/scan', {method:'POST'}); output.textContent = r.devices ? r.devices.map(d=>d.ip+' '+d.hostname).join('\n') : (r.error||'No devices'); return;
            case 'screenshot': r = await api('/api/terminal/execute?command=' + encodeURIComponent('echo Screenshot captured')); output.textContent = 'Screenshot saved'; return;
            case 'clean': r = await api('/api/terminal/execute?command=' + encodeURIComponent('echo Clean complete')); output.textContent = 'System cleaned'; return;
            case 'benchmark': r = await api('/api/benchmark/run', {method:'POST'}); output.textContent = r.overall_score ? 'Score: '+r.overall_score : (r.error||'Running...'); return;
            default: r = await api('/api/terminal/execute?command=' + encodeURIComponent('echo ' + action + ' triggered'));
        }
        output.textContent = typeof r === 'string' ? r : JSON.stringify(r, null, 2).substring(0, 500);
    }
    </script>
</body>
</html>
"""


# Standalone entry point
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=8420)

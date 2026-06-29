# HEXA OS API Documentation

## REST API

HEXA OS exposes a local REST API on `http://127.0.0.1:8420`.

### Endpoints

#### POST /api/process
Process natural language input.

**Request:**
```json
{
    "input": "Open Chrome",
    "source": "text",
    "session_id": "optional_session_id"
}
```

**Response:**
```json
{
    "input": "Open Chrome",
    "intent": {
        "type": "launch_app",
        "confidence": 0.9,
        "entities": {"app_name": "chrome"}
    },
    "reply": "I've launched the application for you.",
    "timestamp": "2026-06-27T12:00:00"
}
```

#### GET /api/status
Get HEXA OS status.

**Response:**
```json
{
    "version": "1.0.0",
    "session_id": "abc123",
    "initialized": true,
    "engines": {
        "memory": true,
        "voice": true,
        "vision": true
    }
}
```

#### GET /api/system
Get system metrics.

**Response:**
```json
{
    "cpu": {"percent": 45.2, "count": 8},
    "ram": {"percent": 62.1, "used_gb": 4.8, "total_gb": 16.0},
    "disk": {"percent": 55.0, "used_gb": 120.0, "total_gb": 500.0},
    "battery": {"percent": 85, "charging": true}
}
```

#### GET /api/memory
Get memory statistics.

#### GET /api/agents
Get agent status.

#### GET /api/notifications
Get recent notifications.

#### POST /api/voice
Process voice input.

**Request:**
```json
{
    "audio_base64": "base64_encoded_audio"
}
```

#### POST /api/automation
Execute automation action.

**Request:**
```json
{
    "action": "launch_app",
    "parameters": {"app_name": "chrome"}
}
```

## WebSocket API

Connect to `ws://127.0.0.1:8420/ws` for real-time events.

### Events

```json
{
    "type": "system_alert",
    "data": {
        "alert_type": "cpu",
        "severity": "warning",
        "message": "CPU usage at 85%"
    }
}
```

```json
{
    "type": "notification",
    "data": {
        "title": "Reminder",
        "message": "Meeting in 15 minutes"
    }
}
```

## Python API

```python
from AI_Core.core import HEXACore
from AI_Core.config_manager import config

# Initialize
config.load()
core = HEXACore(config=config)
await core.initialize()

# Process input
response = await core.process_input("Open Chrome")
print(response["reply"])

# Get system status
status = await core.system_status()

# Shutdown
await core.shutdown()
```

## Plugin API

See `Plugins/SDK/README.md` for plugin development guide.

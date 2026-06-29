<<<<<<< HEAD
# HEXA_Asst
=======
﻿# HEXA OS

**An AI Operating System that lives inside your computer.**

HEXA OS is a production-grade AI Operating Layer for Windows that provides natural language understanding, system automation, persistent memory, voice interaction, and proactive assistance.

## Quick Start

### Requirements
- Windows 10/11
- Python 3.10+
- 8GB+ RAM recommended
- GPU optional (for local LLM inference)

### Installation

```bash
# Clone the repository
git clone https://github.com/your-repo/HEXA-os.git
cd HEXA-os

# Run the installer
Installer\install.bat

# Or manually:
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

# Start HEXA OS
python main.py
```

### First Run

1. Start HEXA OS with `python main.py`
2. Configure your preferred LLM in `config.toml`
3. Start talking to HEXA!

## Architecture

```
HEXA-OS/
â”œâ”€â”€ AI_Core/              # Central orchestration
â”‚   â”œâ”€â”€ core.py          # Main orchestrator
â”‚   â”œâ”€â”€ config_manager.py
â”‚   â”œâ”€â”€ Memory/          # Persistent memory system
â”‚   â”œâ”€â”€ Context/         # System state tracking
â”‚   â”œâ”€â”€ Reasoning/       # Intent detection
â”‚   â”œâ”€â”€ Planning/        # Task decomposition
â”‚   â”œâ”€â”€ Agents/          # Specialized AI agents
â”‚   â””â”€â”€ Knowledge/       # Knowledge graph
â”œâ”€â”€ Voice/               # Speech I/O
â”œâ”€â”€ Vision/              # Screen understanding
â”œâ”€â”€ Automation/          # System control
â”œâ”€â”€ Security/            # Encryption & permissions
â”œâ”€â”€ Services/            # System monitoring
â”œâ”€â”€ Plugins/             # Plugin system
â”œâ”€â”€ Scheduler/           # Task scheduling
â”œâ”€â”€ UI/                  # Notifications & overlay
â”œâ”€â”€ Database/            # SQLite storage
â”œâ”€â”€ Models/              # LLM models
â”œâ”€â”€ Tests/               # Test suite
â”œâ”€â”€ Docs/                # Documentation
â””â”€â”€ main.py              # Entry point
```

## Features

### Voice Interaction
- Wake word detection ("HEXA")
- Speech-to-text (Faster Whisper)
- Text-to-speech (Piper)
- Always listening, low CPU usage

### System Understanding
- Screen OCR and analysis
- UI element recognition
- Application detection
- Context awareness

### Automation
- Launch/close applications
- Window management
- File operations
- Keyboard/mouse automation
- Event-driven rules

### Memory
- Conversation history
- Long-term memory with embeddings
- User preference learning
- Semantic search

### Developer Tools
- IDE integration (VS Code, Cursor, etc.)
- Code generation and explanation
- Git operations
- Build automation
- Error diagnosis

### Security
- Data encryption (Fernet)
- Permission system
- Audit logging
- Plugin sandboxing

## Configuration

Edit `config.toml` to customize:

```toml
[ai]
default_model = "llama3.1"
temperature = 0.7

[voice]
wake_word = "HEXA"
tts_voice = "en_US-lessac-medium"

[monitoring]
cpu_alert_threshold = 85
ram_alert_threshold = 80
```

## Plugin Development

See `Plugins/SDK/README.md` for plugin development guide.

```python
class Plugin:
    def __init__(self, sdk=None):
        self.sdk = sdk

    async def initialize(self):
        await self.sdk.register_command("my_command", self.handler)

    async def handler(self, parameters):
        return {"result": "success"}
```

## Commands

| Command | Description |
|---------|-------------|
| `status` | Show HEXA OS status |
| `system` | Show system metrics |
| `agents` | Show agent status |
| `memory` | Show memory stats |
| `help` | Show help |
| `exit` | Shutdown |

## Natural Language Examples

- "Open Chrome"
- "What's my system status?"
- "Continue my work from yesterday"
- "Write a Python function to sort a list"
- "Set a reminder for 3pm"
- "Optimize my laptop"
- "Draft an email to John"

## License

MIT License

## Author

HEXA Project - 2026
>>>>>>> 29c47b3 (initial commit)

# HEXA OS - Deployment Guide

## System Requirements

### Minimum
- OS: Windows 10 (64-bit)
- RAM: 4GB
- Storage: 2GB free
- CPU: Dual-core 2GHz

### Recommended
- OS: Windows 11
- RAM: 8GB+
- Storage: 10GB free
- CPU: Quad-core 3GHz+
- GPU: NVIDIA GTX 1060+ (for local LLM)

## Installation Methods

### Method 1: Installer (Recommended)

```batch
cd HEXA-OS
Installer\install.bat
```

### Method 2: Manual Installation

```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install core dependencies
pip install pydantic toml loguru rich

# Install AI dependencies
pip install torch transformers sentence-transformers

# Install voice dependencies
pip install faster-whisper sounddevice soundfile

# Install automation dependencies
pip install pyautogui pywin32 psutil

# Install vision dependencies
pip install opencv-python mss Pillow

# Install remaining dependencies
pip install -r requirements.txt
```

### Method 3: Docker (Experimental)

```bash
docker build -t HEXA-os .
docker run -it HEXA-os
```

## Configuration

### 1. LLM Setup

HEXA OS supports multiple LLM backends:

**Option A: Ollama (Recommended for local)**
```bash
# Install Ollama
winget install Ollama.Ollama

# Pull a model
ollama pull llama3.1

# Update config.toml
[ai]
default_model = "llama3.1"
```

**Option B: OpenAI API**
```bash
# Set environment variable
set OPENAI_API_KEY=your_key_here

# Update config.toml
[ai]
default_model = "gpt-4"
```

### 2. Voice Setup

```toml
[voice]
wake_word = "HEXA"
tts_engine = "piper"
tts_voice = "en_US-lessac-medium"
```

### 3. Security Setup

```toml
[security]
encryption_enabled = true
audit_logging = true
plugin_sandbox = true
```

## Running as Service

### Windows Service

```batch
# Install as Windows service
sc create HexaOS binPath= "C:\path\to\HEXA-OS\venv\Scripts\python.exe C:\path\to\HEXA-OS\main.py"
sc start HexaOS
```

### Task Scheduler

1. Open Task Scheduler
2. Create Basic Task
3. Trigger: At log on
4. Action: Start program
   - Program: `C:\path\to\HEXA-OS\venv\Scripts\python.exe`
   - Arguments: `C:\path\to\HEXA-OS\main.py`

## Performance Tuning

### Reducing Memory Usage

```toml
[ai]
quantization = "4bit"

[voice]
stt_engine = "tiny"  # Use smaller model

[vision]
screenshot_interval_ms = 5000  # Less frequent captures
```

### GPU Acceleration

Ensure CUDA is installed:
```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

## Troubleshooting

### Common Issues

**Issue: "Module not found" errors**
```bash
pip install -r requirements.txt
```

**Issue: Voice not working**
- Check microphone permissions
- Install sounddevice: `pip install sounddevice`
- Test with: `python -c "import sounddevice; print(sounddevice.query_devices())"`

**Issue: High CPU usage**
- Reduce monitoring interval in config.toml
- Use smaller LLM model
- Disable vision monitoring

**Issue: Database errors**
- Delete `Database/HEXA.db` and restart
- Check disk space

## Backup and Restore

### Backup
```bash
# Backup database
copy Database\HEXA.db Database\HEXA_backup_%date%.db

# Backup configuration
copy config.toml config_backup.toml
```

### Restore
```bash
copy Database\HEXA_backup.db Database\HEXA.db
copy config_backup.toml config.toml
```

## Updating

```bash
# Pull latest changes
git pull origin main

# Update dependencies
pip install -r requirements.txt --upgrade

# Restart HEXA OS
python main.py
```

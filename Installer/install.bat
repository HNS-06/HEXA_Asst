@echo off
REM HEXA OS Installer for Windows
REM ==================================

echo.
echo ========================================
echo   HEXA OS Installer v1.0.0
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

echo [1/5] Checking Python version...
python -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10+ required'"
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10 or higher is required.
    pause
    exit /b 1
)
echo       Python version OK

echo.
echo [2/5] Creating virtual environment...
if not exist "venv" (
    python -m venv venv
)
echo       Virtual environment ready

echo.
echo [3/5] Activating virtual environment...
call venv\Scripts\activate.bat

echo.
echo [4/5] Installing dependencies...
pip install --upgrade pip >nul 2>&1
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [WARNING] Some dependencies failed to install. 
    echo HEXA OS will run with reduced functionality.
)

echo.
echo [5/5] Creating directories...
if not exist "Database" mkdir Database
if not exist "Logs" mkdir Logs
if not exist "Models" mkdir Models
if not exist "Plugins\SDK" mkdir Plugins\SDK

echo.
echo ========================================
echo   Installation Complete!
echo ========================================
echo.
echo To start HEXA OS:
echo   1. Run: venv\Scripts\activate.bat
echo   2. Run: python main.py
echo.
echo For first-time setup:
echo   1. Download an LLM model (e.g., Llama 3.1)
echo   2. Place it in the Models/ directory
echo   3. Configure settings in config.toml
echo.
echo Documentation: Docs/
echo.
pause

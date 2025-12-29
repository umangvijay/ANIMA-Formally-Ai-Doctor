@echo off
echo ========================================
echo    AI DOCTOR - Medical Assistant
echo    Powered by Meditron-7B and Gemini
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8+ from python.org
    pause
    exit /b 1
)

REM Check for virtual environment
if exist "venv" (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo Installing dependencies...
    pip install -r requirements.txt
)

REM Load environment variables if .env exists
if exist ".env" (
    echo Loading environment variables...
    for /f "delims=" %%i in ('type .env ^| findstr /v "^#"') do set %%i
)

REM Start the application
echo.
echo Starting AI Doctor...
python run.py

pause
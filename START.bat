@echo off
title AI Doctor - Medical Assistant
color 0A
cls

echo =====================================
echo    AI DOCTOR - MEDICAL ASSISTANT
echo =====================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found! Please install Python 3.8+
    pause
    exit
)

REM Run the unified launcher
python run_app.py

pause
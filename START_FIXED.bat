@echo off
title AI Doctor - Medical Assistant
cls

echo ============================================
echo     AI DOCTOR - FIXED VERSION
echo ============================================
echo.
echo Starting application...
echo.

REM Use the all-in-one launcher that's most stable
python run_all_in_one.py

if errorlevel 1 (
    echo.
    echo ============================================
    echo If that didn't work, try manual start:
    echo.
    echo Step 1: Open a new terminal and run:
    echo    python api_simple.py
    echo.
    echo Step 2: Open another terminal and run:
    echo    streamlit run app_fixed.py --server.port 8502
    echo ============================================
    pause
)
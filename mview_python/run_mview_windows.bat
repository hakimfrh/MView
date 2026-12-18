@echo off
title MView Studio - Windows Companion
cd /d "%~dp0"
python main.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Aplikasi berhenti dengan kode error: %ERRORLEVEL%
    pause
)

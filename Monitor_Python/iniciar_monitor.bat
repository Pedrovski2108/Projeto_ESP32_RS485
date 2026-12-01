@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python monitor_rs485.py
) else (
    py -3 monitor_rs485.py
)
if errorlevel 1 pause

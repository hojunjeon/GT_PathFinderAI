@echo off
setlocal
title PathFinder AI Servers - Ctrl+C to stop

set "SCRIPT_DIR=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%scripts\start-dev.ps1"

if errorlevel 1 (
  echo.
  echo Server startup failed. Check the message above.
  pause
  exit /b %errorlevel%
)

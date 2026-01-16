@echo off
title Advanced Obstacle Detection System
color 0A

echo.
echo ========================================
echo   ADVANCED OBSTACLE DETECTION SYSTEM
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python from https://python.org
    pause
    exit /b 1
)

REM Run the launcher
python start_system.py

pause
@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

:: ═══ Check Python Installation ═══
where py >nul 2>&1
if %errorlevel% neq 0 (
    where python >nul 2>&1
    if %errorlevel% neq 0 (
        echo.
        echo  ERROR: Python is not installed or not in PATH.
        echo.
        echo  Please install Python 3.8+ from:
        echo    https://www.python.org/downloads/
        echo.
        echo  Make sure to check "Add Python to PATH" during installation.
        echo.
        pause
        exit /b 1
    )
    set "PYTHON_CMD=python"
) else (
    set "PYTHON_CMD=py"
)

:: ═══ Create venv if missing ═══
if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment...
    %PYTHON_CMD% -m venv venv
    if %errorlevel% neq 0 (
        echo Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo Virtual environment created.
)

:: ═══ Install requirements if missing ═══
if not exist "venv\Lib\site-packages\pystray" (
    echo Installing dependencies...
    "venv\Scripts\pip.exe" install -r requirements.txt
    if %errorlevel% neq 0 (
        echo Failed to install dependencies.
        pause
        exit /b 1
    )
    echo Dependencies installed.
)

:: ═══ Launch WireGate (with console for debugging) ═══
echo Starting WireGate...
"venv\Scripts\python.exe" "wiregate.pyw"
if errorlevel 1 (
    echo.
    echo Error occurred! Exit code: %errorlevel%
    pause
)

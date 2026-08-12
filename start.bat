@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================
echo   Pinch Control AR - Setup and Launch
echo ============================================
echo.

where py >nul 2>&1
if %errorlevel%==0 (
    set PY_CMD=py -3.10
    py -3.10 --version >nul 2>&1
    if not %errorlevel%==0 (
        set PY_CMD=py
    )
) else (
    set PY_CMD=python
)

echo Using Python command: %PY_CMD%
%PY_CMD% --version
if not %errorlevel%==0 (
    echo.
    echo [ERROR] Python was not found on your PATH.
    echo Please install Python 3.10 and check "Add Python to PATH" during setup.
    echo See README.md for the download link.
    pause
    exit /b 1
)

if not exist "venv\" (
    echo.
    echo [Setup] No virtual environment found. Creating one in .\venv ...
    %PY_CMD% -m venv venv
    if not %errorlevel%==0 (
        echo [ERROR] Failed to create the virtual environment.
        pause
        exit /b 1
    )
) else (
    echo.
    echo [Setup] Virtual environment already exists, skipping creation.
)

echo.
echo [Setup] Activating virtual environment...
call "venv\Scripts\activate.bat"
if not %errorlevel%==0 (
    echo [ERROR] Failed to activate the virtual environment.
    pause
    exit /b 1
)

echo.
echo [Setup] Installing/updating dependencies from requirements.txt ...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt
if not %errorlevel%==0 (
    echo [ERROR] Failed to install dependencies. Check the output above.
    pause
    exit /b 1
)

echo.
echo [Setup] Checking for FFmpeg on PATH ...
where ffmpeg >nul 2>&1
if %errorlevel%==0 (
    echo [Setup] FFmpeg found.
) else (
    echo [Setup] FFmpeg not found. Attempting automatic install via winget ...
    where winget >nul 2>&1
    if %errorlevel%==0 (
        winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
        echo.
        echo [Setup] Re-checking for FFmpeg ...
        where ffmpeg >nul 2>&1
        if %errorlevel%==0 (
            echo [Setup] FFmpeg installed successfully.
        ) else (
            echo [WARNING] FFmpeg still not detected on PATH.
            echo You may need to restart your terminal, or add FFmpeg to PATH manually.
            echo See the "FFmpeg Requirement" section in README.md.
        )
    ) else (
        echo [WARNING] winget is not available on this system, so FFmpeg could not be installed automatically.
        echo Please install FFmpeg manually and add it to PATH.
        echo See the "FFmpeg Requirement" section in README.md.
    )
)

echo.
echo ============================================
echo   Launching Pinch Control AR ...
echo ============================================
echo.
python pinch-control-ar.py

echo.
echo Application closed.
pause

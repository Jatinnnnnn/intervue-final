@echo off
cd /d "%~dp0"
python --version
if errorlevel 1 goto failed
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
if not exist ".env" copy ".env.example" ".env" >nul
echo.
echo Step 1 done: Python packages installed and .env created.
echo.
echo NEXT STEPS
echo   1. Open .env and fill your AI provider key and model.
echo      The database needs no setup: intervue.sqlite3 is created automatically.
echo   2. Check everything:   python check_setup.py --live
echo   3. Start the app:      START_WINDOWS.bat
echo.
echo Full instructions in SETUP_HINGLISH.md.
pause
exit /b 0
:failed
echo Setup failed. Install Python 3.11 or newer with Add Python to PATH enabled.
echo If Python works, check the dependency error above and your internet connection.
pause
exit /b 1

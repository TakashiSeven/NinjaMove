@echo off
REM Run NinjaMove in debug mode with console output visible
REM Press Ctrl+C to stop

cd /d "%~dp0"
python ninjamove.py --debug
pause

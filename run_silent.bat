@echo off
REM Run NinjaMove without console window (background mode)

cd /d "%~dp0"
start "" pythonw ninjamove.py %*

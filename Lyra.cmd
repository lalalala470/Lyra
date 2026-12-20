@echo off
cd /d "%~dp0"
call app\run-python.cmd app.py
if errorlevel 1 pause

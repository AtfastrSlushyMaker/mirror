@echo off
cd /d "%~dp0"
start "" http://127.0.0.1:8738
python cli.py serve
pause

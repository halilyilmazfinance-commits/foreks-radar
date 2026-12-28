@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe -X utf8 -u radar.py --live
pause

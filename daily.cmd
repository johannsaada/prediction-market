@echo off
rem Daily experiment. Scheduled tasks: "PM-morning" (daily.cmd morning), "PM-evening" (daily.cmd evening).
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" -m scripts.daily %1 >> "data\daily.log" 2>&1

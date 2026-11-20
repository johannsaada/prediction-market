@echo off
rem Called by the Windows scheduled task "PredictionMarketCycle".
cd /d "%~dp0"
".venv\Scripts\python.exe" -m scripts.run_cycle >> "data\cycle.log" 2>&1

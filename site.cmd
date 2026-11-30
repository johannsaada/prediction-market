@echo off
rem Open the betting results site (http://127.0.0.1:8765). Starts the local server first when it is not running.
cd /d "%~dp0"
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://127.0.0.1:8765/api/meta | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '.venv\Scripts\pythonw.exe' -ArgumentList '-m','web.server' -WorkingDirectory '%~dp0.'"
  powershell -NoProfile -Command "for ($i = 0; $i -lt 40; $i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 http://127.0.0.1:8765/api/meta | Out-Null; exit 0 } catch { Start-Sleep -Milliseconds 500 } }; exit 1"
  if errorlevel 1 (
    echo Le serveur ne demarre pas: le port 8765 est peut-etre pris par un autre programme.
    pause
    exit /b 1
  )
)
start "" http://127.0.0.1:8765/

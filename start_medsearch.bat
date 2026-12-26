@echo off
title MedSearch - keep this window open
cd /d "%~dp0"
curl.exe -s -m 3 -o NUL http://127.0.0.1:8765/ && (start "" http://127.0.0.1:8765/ & exit /b 0)
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
echo Starting MedSearch. This can take a minute. Your browser opens when it is ready.
echo Keep this window open while you use MedSearch. Close it to stop.
start "" /b powershell -NoProfile -Command "for($i=0;$i -lt 150;$i++){ curl.exe -s -m 3 -o NUL http://127.0.0.1:8765/; if($LASTEXITCODE -eq 0){ Start-Process 'http://127.0.0.1:8765/'; break }; Start-Sleep 2 }"
"%PY%" -m medsearch.server
echo MedSearch stopped. If there is an error above, check the setup steps in README.md.
if not defined MEDSEARCH_NOPAUSE pause

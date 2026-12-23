@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Braquet
rem Deja lance (par exemple au demarrage de Windows) : on ouvre seulement l'app
netstat -ano | findstr /r /c:":8765 .*LISTENING" >nul
if not errorlevel 1 (
  if /i not "%~1"=="--arriere-plan" start "" http://127.0.0.1:8765
  exit /b 0
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 ou plus recent est requis : https://www.python.org/downloads/
  echo Coche "Add python.exe to PATH" pendant l'installation, puis relance ce fichier.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Premiere installation, une minute...
  python -m venv .venv
)
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r backend\requirements.txt
if errorlevel 1 (
  echo L'installation des dependances a echoue.
  pause
  exit /b 1
)
if /i not "%~1"=="--arriere-plan" start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8765"
cd backend
"..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload --reload-dir app
pause

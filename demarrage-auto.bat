@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Braquet au demarrage de Windows
rem Lance Braquet en arriere-plan a l'ouverture de ta session Windows (sans droits administrateur).
rem Pour l'enlever : demarrage-auto.bat retirer
set "LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Braquet.lnk"
set "BRQ=%~dp0"
if /i "%~1"=="retirer" (
  del "%LNK%" 2>nul
  echo Braquet ne demarrera plus avec Windows.
  pause
  exit /b 0
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath=(Join-Path $env:BRQ 'start.bat'); $s.Arguments='--arriere-plan'; $s.WorkingDirectory=$env:BRQ; $s.WindowStyle=7; $s.Save()"
if errorlevel 1 (
  echo Le raccourci n'a pas pu etre cree.
  pause
  exit /b 1
)
echo Braquet demarrera en arriere-plan (fenetre reduite) a chaque ouverture de session.
echo Pense a regler la mise en veille de ton PC si tu veux l'ouvrir depuis ton telephone.
echo Pour l'enlever : demarrage-auto.bat retirer
pause

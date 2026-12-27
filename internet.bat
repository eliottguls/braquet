@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Braquet par internet
rem Ouvre Braquet a tout navigateur avec Tailscale Funnel, derriere un mot de passe et un code a usage unique.
rem Seule la porte protegee (port 8766) est publiee, jamais l'app elle-meme (port 8765).
rem Pour tout fermer : internet.bat couper
set "TS="
for /f "delims=" %%i in ('where tailscale 2^>nul') do if not defined TS set "TS=%%i"
if not defined TS if exist "C:\Program Files\Tailscale\tailscale.exe" set "TS=C:\Program Files\Tailscale\tailscale.exe"
if not defined TS (
  echo Tailscale n'est pas installe sur ce PC : https://tailscale.com/download/windows
  pause
  exit /b 1
)
if /i "%~1"=="couper" (
  "%TS%" funnel --https=8443 off
  "%TS%" funnel status
  echo Verifie ci-dessus qu'aucune adresse n'est marquee "Funnel on".
  pause
  exit /b 0
)
curl -s -o nul http://127.0.0.1:8765/api/status
if errorlevel 1 (
  echo Lance d'abord Braquet avec start.bat, puis relance ce fichier.
  pause
  exit /b 1
)
start "" http://127.0.0.1:8765/internet
echo Dans la page qui s'ouvre, choisis ton mot de passe et active le code a usage unique.
echo Quand la page affiche "Acces actif", reviens ici.
pause
curl -s http://127.0.0.1:8765/api/internet | findstr /c:"\"actif\":true" >nul
if errorlevel 1 (
  echo La connexion protegee n'est pas active : rien n'a ete ouvert.
  pause
  exit /b 1
)
curl -s http://127.0.0.1:8765/api/internet | findstr /c:"\"ecoute\":true" >nul
if errorlevel 1 (
  echo La porte protegee ne repond pas : ferme Braquet, relance start.bat, puis ce fichier.
  pause
  exit /b 1
)
echo La premiere fois, Tailscale peut afficher un lien pour autoriser Funnel : ouvre-le et accepte.
"%TS%" funnel --bg --https=8443 8766
if errorlevel 1 (
  echo Funnel n'a pas pu demarrer. Rien n'a ete ouvert.
  pause
  exit /b 1
)
"%TS%" funnel status
echo.
echo C'est fait. L'adresse se termine par :8443 et marche dans tout navigateur, PC allume et Braquet lance.
echo Pour tout fermer : internet.bat couper
pause

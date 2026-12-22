@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Braquet sur ton telephone
rem Partage Braquet avec tes appareils Tailscale, en HTTPS. Rien n'est ouvert sur internet.
set "TS="
for /f "delims=" %%i in ('where tailscale 2^>nul') do if not defined TS set "TS=%%i"
if not defined TS if exist "C:\Program Files\Tailscale\tailscale.exe" set "TS=C:\Program Files\Tailscale\tailscale.exe"
if not defined TS (
  echo Tailscale n'est pas installe sur ce PC.
  echo 1. Installe-le : https://tailscale.com/download/windows
  echo 2. Connecte-toi avec le meme compte sur ce PC et sur ton telephone.
  echo 3. Relance ce fichier.
  pause
  exit /b 1
)
echo Partage de Braquet avec tes appareils Tailscale...
echo La premiere fois, Tailscale affiche un lien pour activer le HTTPS :
echo ouvre-le, accepte, puis reviens dans cette fenetre.
echo.
"%TS%" serve --bg 8765
if errorlevel 1 (
  echo.
  echo Le partage n'a pas pu demarrer. Verifie que Tailscale est connecte, puis relance ce fichier.
  pause
  exit /b 1
)
echo.
"%TS%" serve status
echo.
echo C'est fait, une fois pour toutes : Tailscale garde ce partage apres un redemarrage.
echo Sur ton telephone, active Tailscale et ouvre l'adresse https://... ci-dessus.
echo L'ecran Import de Braquet affiche aussi un QR code a scanner.
echo Braquet doit etre lance sur ce PC (start.bat) pour que l'adresse reponde.
echo Pour arreter le partage : "%TS%" serve --https=443 off
pause

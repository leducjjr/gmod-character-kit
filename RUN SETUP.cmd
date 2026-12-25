@echo off
rem Double-click this file to set up the kit. It asks before installing anything.
title GMod character kit setup
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\Install-GModKit.ps1" %*
echo.
pause

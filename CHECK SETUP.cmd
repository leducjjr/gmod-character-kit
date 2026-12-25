@echo off
rem Shows what is ready and what is missing. Installs nothing. Can also write your prompt for Claude.
title GMod character kit check
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\Install-GModKit.ps1" -CheckOnly
echo.
pause

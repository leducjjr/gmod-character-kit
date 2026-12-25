@echo off
rem Shows what is ready and what is missing. Changes nothing.
title GMod character kit check
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\Install-GModKit.ps1" -CheckOnly
echo.
pause

@echo off
cd /d "%~dp0"
if not exist config.json copy config.example.json config.json >nul
start "" pythonw orca_vertical_studio.pyw

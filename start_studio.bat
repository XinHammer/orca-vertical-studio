@echo off
cd /d "%~dp0"
if not exist config.json copy config.example.json config.json >nul
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" orca_vertical_studio.pyw
) else (
    start "" pythonw orca_vertical_studio.pyw
)

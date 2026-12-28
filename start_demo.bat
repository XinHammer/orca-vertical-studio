@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" orca_vertical_studio.pyw --demo --lang zh
) else (
    start "" pythonw orca_vertical_studio.pyw --demo --lang zh
)

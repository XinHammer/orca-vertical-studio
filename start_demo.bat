@echo off
cd /d "%~dp0"
echo Starting Orca Vertical Studio in Demo Mode (auto-detects Portrait or Landscape)...
start "" pythonw orca_vertical_studio.pyw --demo

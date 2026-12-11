@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" tools\grab_templates.py %*
) else (
  python tools\grab_templates.py %*
)
echo.
pause

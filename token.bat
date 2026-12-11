@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" tools\grab_token.py %*
) else (
  python tools\grab_token.py %*
)
echo.
pause

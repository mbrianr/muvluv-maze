@echo off
cd /d "%~dp0"
echo Instalando PyInstaller en el entorno del proyecto...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pyinstaller
if errorlevel 1 goto error

echo Compilando MuvLuvAuto.exe ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onefile --noconsole ^
  --name MuvLuvAuto ^
  --icon "assets\maze.ico" ^
  --add-data "config.yaml;." ^
  --add-data "assets\templates;assets\templates" ^
  --add-data "assets\maze.ico;assets" ^
  app.py
if errorlevel 1 goto error

echo.
echo Listo: dist\MuvLuvAuto.exe
echo Copia MuvLuvAuto.exe donde quieras. Al abrirlo crea config.yaml y la carpeta logs.
pause
exit /b 0

:error
echo.
echo Fallo la compilacion. Lee el mensaje de arriba.
pause
exit /b 1

@echo off
setlocal
python "%~dp0scripts\build.py"
if errorlevel 1 (
    echo Dashboard refresh failed. The last successful report was not opened.
    pause
    exit /b 1
)
start "" "%~dp0dist\index.html"

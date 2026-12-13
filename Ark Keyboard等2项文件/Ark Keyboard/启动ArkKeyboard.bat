@echo off
setlocal
if not exist "%~dp0arkkeyboard.exe" (
  echo arkkeyboard.exe not found in %~dp0
  pause
  exit /b 1
)
start "" "%~dp0arkkeyboard.exe" "%~dp0Ark Keyboard.ac"
exit /b 0

@echo off
setlocal
cd /d "%~dp0"
set "EXE=..\Aft Code\0.1.008\bin\arkbench.exe"
if not exist "%EXE%" (
  echo 找不到 0.1.008 宿主：%EXE%
  echo 请先按 README 构建 bin\arkbench.exe。
  pause
  exit /b 1
)
start "" "%EXE%" "%~dp0Ark Bench.ac"
@echo off
setlocal
cd /d "%~dp0"
if not exist node_modules (
  echo Dashboard dependencies are missing. Run install_dashboard.bat first.
  pause
  exit /b 1
)
npm run dev
pause

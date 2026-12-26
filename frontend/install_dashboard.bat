@echo off
setlocal
cd /d "%~dp0"
node --version
if errorlevel 1 (
  echo Node.js is not installed. Install Node.js 22 LTS or a compatible supported version.
  pause
  exit /b 1
)
npm install
if errorlevel 1 goto error
echo Dashboard dependencies installed. Next run run_dashboard.bat.
pause
exit /b 0
:error
echo Dashboard installation failed. Check Node.js and internet connectivity.
pause
exit /b 1

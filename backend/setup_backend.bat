@echo off
setlocal
cd /d "%~dp0"
py -3.11 -m venv .venv
if errorlevel 1 goto error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto error
pip install -r requirements.txt
if errorlevel 1 goto error
echo.
echo Backend setup completed. Next run run_backend.bat.
pause
exit /b 0
:error
echo.
echo Setup failed. Check that Python 3.11 is installed and try again.
pause
exit /b 1

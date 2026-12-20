@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  set "PYTHON=python"
) else (
  where py >nul 2>nul
  if %errorlevel%==0 (
    set "PYTHON=py"
  ) else (
    echo Python was not found. Install Python 3.10 or newer and select Add Python to PATH.
    echo Then close and reopen this window and double click this file again.
    pause
    exit /b 1
  )
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating the app environment...
  %PYTHON% -m venv .venv
  if errorlevel 1 goto :failed
)
echo Installing required packages...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed
echo Starting the Residential Life portal...
".venv\Scripts\python.exe" -m streamlit run app.py
pause
exit /b 0
:failed
echo Setup did not finish. Take a screenshot of the message above.
pause
exit /b 1

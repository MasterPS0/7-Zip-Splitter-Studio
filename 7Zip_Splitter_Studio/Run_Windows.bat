@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto :fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
".venv\Scripts\python.exe" "7Zip_Splitter_Studio.py"
if errorlevel 1 goto :fail
exit /b 0
:fail
echo Failed. Install Python 3.12 x64 and check the output.
pause
exit /b 1

@echo off
setlocal
cd /d "%~dp0"
title Build 7-Zip Splitter Studio for Windows
echo [1/4] Creating Python 3.12 virtual environment...
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto :fail
)
set "PY=%CD%\.venv\Scripts\python.exe"
"%PY%" -c "import struct,sys; assert sys.version_info[:2]==(3,12), 'Python 3.12 required'; assert struct.calcsize('P')==8, 'Use 64-bit Python'" || goto :fail
echo [2/4] Installing dependencies...
"%PY%" -m pip install -r requirements-build.txt || goto :fail
echo [3/4] Running unit tests...
"%PY%" -m unittest discover -s tests -v || goto :fail
echo [4/4] Building standalone Windows executable...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name "7Zip_Splitter_Studio" --icon "app.ico" --add-data "app.ico;." "7Zip_Splitter_Studio.py" || goto :fail
if not exist "dist\7Zip_Splitter_Studio.exe" goto :fail
echo.
echo SUCCESS: dist\7Zip_Splitter_Studio.exe
echo The target computer must have 7-Zip installed or a trusted portable 7z.exe and its DLL beside the EXE.
pause
exit /b 0
:fail
echo.
echo BUILD FAILED. Check the error above. Install Python 3.12 x64 and its Python Launcher if necessary.
pause
exit /b 1

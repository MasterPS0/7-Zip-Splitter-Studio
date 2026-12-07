# 7-Zip Splitter Studio

A professional, multilingual desktop application for splitting large files and folders into multiple 7-Zip archive volumes, with built-in integrity verification and real-time performance monitoring.

## Features

<img width="1079" height="832" alt="Screenshot 2026-12-07 173443" src="https://github.com/user-attachments/assets/271b615a-44d1-4d13-8aa4-df351388cf92" />

- Modern dark-themed graphical interface.
- Support for 30 languages.
- Large file and folder splitting.
- Custom archive volume sizes.
- High-speed splitting without compression.
- Automatic archive integrity verification.
- CRC error and corrupted data detection.
- Missing archive volume detection.
- Real-time system and 7-Zip CPU usage.
- Live operation progress.
- Cancel active operations.
- Export activity logs.
- Automatic 7-Zip detection.
- Windows executable build support.

## Requirements

- Python 3.12 (64-bit)
- 7-Zip
- psutil
- PyInstaller (for EXE builds)

## Installation

Install the required dependencies:

`python -m pip install -r requirements.txt`

Launch the application:

`python 7Zip_Splitter_Studio.py`

## Build Windows EXE

Run `Build_Windows_EXE.bat` to automatically install dependencies, run tests, and build the executable.

Output: `dist/7Zip_Splitter_Studio.exe`

## Supported Platforms

- Windows
- macOS
- Linux

## Technologies

Python · Tkinter · 7-Zip · psutil · PyInstaller

## Disclaimer

Archive integrity verification detects data corruption but does not guarantee the authenticity of the original files.

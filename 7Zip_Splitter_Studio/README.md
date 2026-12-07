# 7-Zip Splitter Studio

Multilingual Tkinter desktop application with offline UI translations, live measured CPU usage, large-file/folder splitting, and archive integrity tests using an external 7-Zip executable.

## Windows quick start
Install Python 3.12 x64 (including the Python launcher) and official 7-Zip, then run Run_Windows.bat. Double-click Build_Windows_EXE.bat to create dist\7Zip_Splitter_Studio.exe. The built executable includes Python and psutil, but requires 7-Zip separately. A trusted portable 7z.exe and matching 7z.dll beside the executable are also supported.

## Other platforms
Install 7-Zip and use Python 3.12 with Tk support:
```sh
python3 -m pip install -r requirements.txt
python3 7Zip_Splitter_Studio.py
```
Use the first volume (.7z.001) for existing split archives. Sizes use decimal GB. Progress is emitted by 7-Zip; CPU usage is measured by psutil and normalized to total logical-CPU capacity. The optional language file locale_extra.json can extend the 30 built-in UI languages. Copy locale_extra.example.json and edit its values. Raw CLI diagnostics and native dialogs may remain in their original language. RTL text justification is supported, not full mirrored layout.

## Tests
```sh
python -m unittest discover -s tests -v
```
These tests cover the code and synthetic subprocess output. Real 7-Zip integration, graphical rendering and Windows EXE builds have not been executed in the Linux test environment. See README_AR.md for detailed Arabic instructions.

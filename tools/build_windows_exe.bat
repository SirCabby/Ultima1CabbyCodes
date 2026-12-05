@echo off
rem Builds a standalone dist\Ultima1SaveEditor.exe (no Python needed to run it).
rem Run this on Windows with Python 3.9+ installed.
setlocal
cd /d "%~dp0.."
py -3 -m pip install --user --upgrade pyinstaller PySide6 || goto fail
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name Ultima1SaveEditor u1editor.py || goto fail
echo.
echo Done: dist\Ultima1SaveEditor.exe  - copy it anywhere, e.g. next to your PLAYER1.U1 save files.
pause
exit /b 0
:fail
echo Build failed.
pause
exit /b 1

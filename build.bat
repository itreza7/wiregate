@echo off
REM Build WireGate.exe — run from the project root
REM Requires: pip install pyinstaller pystray pillow

@REM echo === Installing build dependencies ===
@REM pip install pyinstaller pystray pillow --quiet

echo === Building EXE ===
pyinstaller wiregate.spec --noconfirm

echo === Copying to project root ===
copy /Y "dist\WireGate.exe" "WireGate.exe"

echo === Cleaning build artifacts ===
rmdir /S /Q build 2>NUL
rmdir /S /Q dist 2>NUL

echo.
echo Done!  Place the following in the same folder:
echo   WireGate.exe
echo   bin\wireproxy.exe
echo   configs\*.conf
echo   settings.json  (auto-created on first run)

@echo off
echo Cleaning previous builds...
rmdir /s /q build
rmdir /s /q dist

echo Building BMS Nexus Recommend Executable...
py -3 -m pip install -r requirements.txt
py -3 -m PyInstaller --noconfirm --onefile --windowed --add-data "static;static/" --add-data "templates;templates/" --name "BMS_Recommend" launcher.py
echo Build complete! The executable is located in the dist folder.
pause

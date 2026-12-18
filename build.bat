@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo ==========================================
echo   CellHub - Build installer
echo ==========================================
echo.

python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo [1/3] Installing PyInstaller ...
    python -m pip install pyinstaller
) else (
    echo [1/3] PyInstaller already installed
)

echo [2/3] Building the application bundle ...
python -m PyInstaller ^
    --noconfirm --clean --onedir --windowed ^
    --name CellHub ^
    --icon assets/logo.ico ^
    --version-file version_info.txt ^
    --add-data "assets;assets" ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.QtMultimedia ^
    --exclude-module PySide6.QtCharts ^
    --exclude-module PySide6.QtDataVisualization ^
    --exclude-module tkinter ^
    main.py
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed.
    pause
    exit /b 1
)

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
    echo.
    echo [ERROR] Inno Setup 6 was not found. Install it from https://jrsoftware.org/isdl.php
    pause
    exit /b 1
)

echo [3/3] Compiling the installer ...
"%ISCC%" installer.iss
if errorlevel 1 (
    echo.
    echo [ERROR] Installer compilation failed.
    pause
    exit /b 1
)

echo [4/4] Writing installer checksum ...
powershell -NoProfile -Command "$h = (Get-FileHash 'installer_output\CellHubSetup-1.2.4.exe' -Algorithm SHA256).Hash.ToLower(); Set-Content -Path 'installer_output\CellHubSetup-1.2.4.exe.sha256' -Value ($h + '  CellHubSetup-1.2.4.exe') -Encoding ascii"
if errorlevel 1 (
    echo.
    echo [ERROR] Checksum creation failed.
    pause
    exit /b 1
)

echo.
echo Done: installer_output\CellHubSetup-1.2.4.exe
echo.
pause

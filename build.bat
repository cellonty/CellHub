@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo ==========================================
echo   CellHub - Build application and setup
echo ==========================================
echo.

python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller ...
    python -m pip install pyinstaller
)

echo [1/3] Building the application bundle ...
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
    echo [ERROR] Application build failed.
    pause
    exit /b 1
)

echo [2/3] Building CellHub Setup wizard ...
python -m PyInstaller ^
    --noconfirm --clean --onefile --windowed ^
    --name CellHubSetup-1.2.4 ^
    --icon assets/logo.ico ^
    --version-file installer_version_info.txt ^
    --distpath installer_output ^
    --workpath build_setup ^
    --add-data "dist\CellHub;payload" ^
    --add-data "assets;assets" ^
    --add-data "README.md;payload" ^
    --add-data "LICENSE;payload" ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.QtMultimedia ^
    --exclude-module PySide6.QtCharts ^
    --exclude-module PySide6.QtDataVisualization ^
    --exclude-module tkinter ^
    --paths installer ^
    installer\setup_main.py
if errorlevel 1 (
    echo.
    echo [ERROR] Setup wizard build failed.
    pause
    exit /b 1
)

echo [3/3] Writing installer checksum ...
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

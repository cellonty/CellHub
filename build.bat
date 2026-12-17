@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo ==========================================
echo   CellHub - Build executable
echo ==========================================
echo.

python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo [1/3] Installing PyInstaller ...
    python -m pip install pyinstaller
) else (
    echo [1/3] PyInstaller already installed
)

echo [2/3] Building CellHub.exe ...
python -m PyInstaller ^
    --noconfirm --clean --onefile --windowed ^
    --runtime-tmpdir . ^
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

echo.
echo [3/3] Done: dist\CellHub.exe
echo.
pause

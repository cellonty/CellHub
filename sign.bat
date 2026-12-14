@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if "%~1"=="" (
    echo Usage: sign.bat path\to\certificate.pfx password
    echo.
    echo A code signing certificate is required. SmartScreen warnings disappear
    echo only with a certificate issued by a trusted CA.
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0sign.ps1" -PfxPath "%~1" -PfxPassword "%~2"
pause

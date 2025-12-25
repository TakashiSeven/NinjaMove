@echo off
REM Build NinjaMove for Windows 11
REM Output: dist\ninjamove.exe

echo ========================================
echo   NinjaMove - PyInstaller Build
echo ========================================
echo.

REM Check if pyinstaller is available
where pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] PyInstaller not found!
    echo Install with: pip install pyinstaller
    pause
    exit /b 1
)

REM Clean previous build
echo [1/3] Cleaning previous build...
if exist "build" rmdir /s /q "build"
if exist "dist\ninjamove.exe" del /f "dist\ninjamove.exe"

REM Run PyInstaller
echo [2/3] Building executable...
echo.
pyinstaller ninjamove.spec --noconfirm

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

REM Check output
echo.
echo [3/3] Verifying output...
if exist "dist\ninjamove.exe" (
    echo.
    echo ========================================
    echo   BUILD SUCCESSFUL!
    echo ========================================
    echo.
    echo Output: dist\ninjamove.exe
    for %%A in ("dist\ninjamove.exe") do echo Size: %%~zA bytes
    echo.
) else (
    echo [ERROR] Output file not found!
    pause
    exit /b 1
)

pause

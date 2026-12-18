@echo off
setlocal enabledelayedexpansion
title MView Studio - Standalone EXE Compiler
color 0b

echo ================================================================
echo           MVIEW STUDIO - STANDALONE EXE COMPILER
echo ================================================================
echo.

:: 1. Navigate to script directory
cd /d "%~dp0"
echo [*] Working Directory: %CD%

:: 2. Check Python installation
where python >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    color 0c
    echo [ERROR] Python tidak ditemukan di sistem Windows Anda!
    echo Silakan install Python 3.10 atau 3.11 dan centang 'Add Python to PATH'.
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version') do set PYTHON_VER=%%i
echo [*] Python Detected: %PYTHON_VER%

:: 3. Ensure PyInstaller and Dependencies
echo.
echo [*] Memeriksa dan menginstall dependensi yang diperlukan...
python -m pip install -q -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Gagal update dependensi via requirements.txt, melanjutkan build...
)

python -m PyInstaller --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [*] Menginstall PyInstaller...
    python -m pip install pyinstaller
)

:: 4. Ensure Application Icon exists
if not exist "assets\icon.ico" (
    echo [*] Menyiapkan ikon aplikasi...
    python -c "from PIL import Image, ImageDraw; img = Image.new('RGBA', (256, 256), (0,0,0,0)); draw = ImageDraw.Draw(img); draw.rounded_rectangle([12, 12, 244, 244], radius=44, fill=(18, 22, 31, 255), outline=(56, 189, 248, 255), width=6); draw.rounded_rectangle([36, 40, 220, 160], radius=16, fill=(10, 14, 20, 255), outline=(30, 41, 59, 255), width=3); img.save('assets/icon.ico')"
)

:: 5. Clean previous builds and stop any running instance
echo.
echo [*] Memastikan aplikasi tidak sedang berjalan di background...
taskkill /t /f /im MView_Studio.exe >nul 2>&1
ping 127.0.0.1 -n 2 >nul

:: Clean any previous temporary old executables
if exist "dist\MView_Studio_old.exe" del /f /q "dist\MView_Studio_old.exe" >nul 2>&1

if exist "dist\MView_Studio.exe" (
    del /f /q "dist\MView_Studio.exe" >nul 2>&1
    if exist "dist\MView_Studio.exe" (
        :: If file is locked by a background process, move it aside so new build succeeds
        move /y "dist\MView_Studio.exe" "dist\MView_Studio_old.exe" >nul 2>&1
    )
)

echo [*] Membersihkan cache build lama...
if exist "build" rmdir /s /q "build"

:: 6. Compile to Standalone .EXE
echo.
echo ================================================================
echo [*] Memulai proses kompilasi PyInstaller...
echo     (Proses ini memakan waktu sekitar 1 - 2 menit)
echo ================================================================
echo.

pyinstaller --noconsole ^
    --onefile ^
    --name "MView_Studio" ^
    --icon "assets\icon.ico" ^
    --add-data "assets;assets" ^
    --add-data "templates.json;." ^
    --collect-all customtkinter ^
    --collect-all sounddevice ^
    --collect-all _sounddevice_data ^
    --collect-all pystray ^
    --hidden-import "winsdk.windows.media.control" ^
    --hidden-import "pycaw.pycaw" ^
    --hidden-import "comtypes" ^
    --hidden-import "serial" ^
    --hidden-import "pystray._win32" ^
    --hidden-import "core.screen_mirror_engine" ^
    --clean ^
    main.py

if %ERRORLEVEL% NEQ 0 (
    color 0c
    echo.
    echo ================================================================
    echo [ERROR] Kompilasi GAGAL! Silakan periksa log di atas.
    echo ================================================================
    pause
    exit /b 1
)

:: 7. Copy template defaults to dist for convenience
if exist "templates.json" (
    if not exist "dist\templates.json" (
        copy /y "templates.json" "dist\templates.json" >nul
    )
)

color 0a
echo.
echo ================================================================
echo [SUKSES] MView Studio berhasil dikompilasi menjadi STANDALONE EXE!
echo ================================================================
echo.
echo Lokasi File Eksekutif:
echo   %CD%\dist\MView_Studio.exe
echo.
echo Fitur Autosave Aktif:
echo   - settings.json dan templates.json akan otomatis tersimpan di
echo     folder yang sama dengan file MView_Studio.exe.
echo.
echo Anda dapat memindahkan folder 'dist' atau file 'MView_Studio.exe'
echo ke komputer manapun tanpa perlu install Python!
echo.

set /p LAUNCH="Jalankan MView_Studio.exe sekarang? (Y/N): "
if /i "!LAUNCH!"=="Y" (
    start "" "dist\MView_Studio.exe"
)

exit /b 0

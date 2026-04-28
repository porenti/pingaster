@echo off
setlocal

echo [1/3] Installing PyInstaller...
pip install pyinstaller --quiet
if errorlevel 1 (
    echo ERROR: pip install failed. Make sure Python is in PATH.
    pause
    exit /b 1
)

echo [2/3] Building pingaster.exe...
pyinstaller ^
    --onefile ^
    --windowed ^
    --name pingaster ^
    --clean ^
    main.py

if errorlevel 1 (
    echo ERROR: build failed. See output above.
    pause
    exit /b 1
)

echo [3/3] Copying config.json to dist\...
copy /Y config.json dist\config.json >nul

echo.
echo ============================================
echo  Build complete!
echo  Executable : dist\pingaster.exe
echo  Config     : dist\config.json
echo
echo  To run: double-click dist\pingaster.exe
echo  Config is created automatically on first run
echo  if config.json is not present next to the exe.
echo ============================================
echo.
pause

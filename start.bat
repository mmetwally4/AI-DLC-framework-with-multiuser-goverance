@echo off
setlocal
cd /d "%~dp0"
title AI-DLC Framework

echo ==============================================================
echo  AI-DLC Framework - Starting...
echo ==============================================================
echo  Folder: %CD%
echo.

where py >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo Python launcher found. Starting server...
    echo.
    py -3 server.py
    set EXITCODE=%ERRORLEVEL%
) else (
    where python >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        echo Python found. Starting server...
        echo.
        python server.py
        set EXITCODE=%ERRORLEVEL%
    ) else (
        echo ERROR: Python was not found in PATH.
        echo Install Python 3.10+ or make Python available in PATH.
        set EXITCODE=9009
    )
)

echo.
echo AI-DLC server stopped. Exit code: %EXITCODE%
if NOT "%EXITCODE%"=="0" (
    echo Review the error above. The window will remain open.
)
pause
endlocal

@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Patcher-AP - TC Installation Inspector

if "%~1"=="" goto :Usage

set "INPUT_ROOT=%~1"
if not exist "%INPUT_ROOT%\NUL" (
    echo [ERROR] Folder not found:
    echo "%INPUT_ROOT%"
    exit /b 1
)

for %%I in ("%INPUT_ROOT%") do set "INPUT_ROOT=%%~fI"
for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"
set "REPORT_DIR=%PROJECT_ROOT%\reports"
set "REPORT=%REPORT_DIR%\tc-install-report.txt"

for %%I in ("%INPUT_ROOT%") do set "INPUT_NAME=%%~nxI"

if /I "%INPUT_NAME%"=="AzurPromilia_TC_game" (
    set "GAME_DIR=%INPUT_ROOT%"
    for %%I in ("%INPUT_ROOT%\..") do set "INSTALL_DIR=%%~fI"
) else (
    if exist "%INPUT_ROOT%\AzurPromilia_TC_game\NUL" (
        set "GAME_DIR=%INPUT_ROOT%\AzurPromilia_TC_game"
        set "INSTALL_DIR=%INPUT_ROOT%"
    ) else (
        set "GAME_DIR=%INPUT_ROOT%"
        for %%I in ("%INPUT_ROOT%\..") do set "INSTALL_DIR=%%~fI"
    )
)

set "DATA_DIR="
if exist "%GAME_DIR%\AzurPromilia_Data\NUL" set "DATA_DIR=%GAME_DIR%\AzurPromilia_Data"
if not defined DATA_DIR (
    for /d %%D in ("%GAME_DIR%\*_Data") do if exist "%%~fD\NUL" set "DATA_DIR=%%~fD"
)

if not exist "%REPORT_DIR%\NUL" mkdir "%REPORT_DIR%"
if errorlevel 1 (
    echo [ERROR] Could not create report folder:
    echo "%REPORT_DIR%"
    exit /b 1
)

(
    echo Azur Promilia TC installation inspection
    echo Generated: %DATE% %TIME%
    echo Inspection mode: READ-ONLY
    echo.
    echo INPUT PATH : %INPUT_ROOT%
    echo GAME DIR   : %GAME_DIR%
    echo INSTALL DIR: %INSTALL_DIR%
    echo.
    if /I not "%INPUT_NAME%"=="AzurPromilia_TC_game" if not exist "%INPUT_ROOT%\AzurPromilia_TC_game\NUL" echo WARNING: AzurPromilia_TC_game was not found directly under the supplied path. The supplied path is treated as the game directory.
    echo.
    echo DATA DIRECTORY
    if not defined DATA_DIR (
        echo No *_Data directory was found immediately under the selected game directory.
    ) else (
        echo Data dir: %DATA_DIR%
        echo.
        echo KEY FILES
        call :WriteFile "%DATA_DIR%\resources.assets"
        call :WriteFile "%DATA_DIR%\sharedassets0.assets"
        call :WriteFile "%DATA_DIR%\globalgamemanagers"
        call :WriteFile "%DATA_DIR%\globalgamemanagers.assets"
        call :WriteFolder "%DATA_DIR%\.res\raw_base_package\BundleFiles" ".res\raw_base_package\BundleFiles"
        call :WriteFolder "%DATA_DIR%\.res\default_package\BundleFiles" ".res\default_package\BundleFiles"
        call :WriteFolder "%DATA_DIR%\StreamingAssets\.res\default_package" "StreamingAssets\.res\default_package"
        call :WriteFolder "%DATA_DIR%\StreamingAssets\.res\static_package" "StreamingAssets\.res\static_package"
    )
    echo.
    echo EXECUTABLES IN GAME DIRECTORY
    set "EXE_FOUND=0"
    for %%F in ("%GAME_DIR%\*.exe") do if exist "%%~fF" (
        set "EXE_FOUND=1"
        echo %%~nxF ^| %%~zF bytes
    )
    if not defined EXE_FOUND echo No executable found at the top level of the game directory.
    echo.
    echo POSSIBLE LAUNCHER EXECUTABLES IN INSTALL DIRECTORY
    for %%F in ("%INSTALL_DIR%\*.exe") do if exist "%%~fF" echo %%~nxF ^| %%~zF bytes
    echo.
    echo NOTES
    echo - This report lists directory names, file names, and file sizes only.
    echo - No game resource contents were parsed, decrypted, modified, or replaced.
    echo - A folder layout match does not prove that a patch is compatible with this build.
    echo - Windows executable product-version metadata is not collected by this CMD-only first pass.
    echo - Remove personal directory names before posting this report publicly.
) > "%REPORT%"

if errorlevel 1 (
    echo [ERROR] Report generation failed.
    exit /b 1
)

echo.
echo [OK] Inspection complete. No game files were changed.
echo Report saved to:
echo "%REPORT%"
exit /b 0

:WriteFile
if exist "%~1" (
    for %%F in ("%~1") do echo FOUND: %%~nxF ^| %%~zF bytes
) else (
    echo absent: %~nx1
)
exit /b 0

:WriteFolder
set "FOLDER=%~1"
set "FOLDER_LABEL=%~2"
echo.
echo Folder: %FOLDER_LABEL%
if not exist "%FOLDER%\NUL" (
    echo   absent
    exit /b 0
)
set "FILE_COUNT=0"
for /f %%N in ('dir /b /a-d "%FOLDER%\*.r" 2^>nul ^| find /c /v ""') do set "FILE_COUNT=%%N"
echo   .r file count: %FILE_COUNT%
set "SHOWN=0"
for /f "delims=" %%N in ('dir /b /a-d "%FOLDER%\*.r" 2^>nul') do call :WriteResourceFile "%FOLDER%" "%%N"
exit /b 0

:WriteResourceFile
set /a SHOWN+=1
if %SHOWN% LEQ 25 for %%F in ("%~1\%~2") do echo   %%~nxF ^| %%~zF bytes
exit /b 0

:Usage
echo.
echo Usage:
echo   scripts\inspect-tc-installation.cmd "D:\Games\AzurPromilia_TC"
echo.
echo You may pass either the folder containing AzurPromilia_TC_game,
echo or the AzurPromilia_TC_game folder itself.
echo.
echo This script uses CMD only and does not modify game files.
exit /b 2

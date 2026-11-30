@echo off
setlocal EnableExtensions
title Patcher-AP - UnityCN Bundle Probe (READ-ONLY)

if "%~1"=="" goto :Usage

for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%PROJECT_ROOT%\scripts\probe_unitycn_bundle.py" --file "%~1" %2 %3 %4 %5 %6 %7 %8 %9
    exit /b %errorlevel%
)

where python >nul 2>nul
if %errorlevel%==0 (
    python "%PROJECT_ROOT%\scripts\probe_unitycn_bundle.py" --file "%~1" %2 %3 %4 %5 %6 %7 %8 %9
    exit /b %errorlevel%
)

echo [ERROR] Could not find a Python interpreter ("py" or "python") on PATH.
echo Install Python 3 from https://www.python.org/downloads/windows/ and try again.
exit /b 1

:Usage
echo.
echo Usage:
echo   scripts\probe-unitycn-bundle.cmd "D:\Games\AzurPromilia_TC\...\somefile.r" [extra options]
echo.
echo This is a READ-ONLY feasibility probe. It never modifies the file you point it at.
echo Extra options are passed through to probe_unitycn_bundle.py, for example:
echo   scripts\probe-unitycn-bundle.cmd "...\somefile.r" --peek-block 0
echo.
echo See scripts\probe_unitycn_bundle.py for the full option list and safety notes.
exit /b 2

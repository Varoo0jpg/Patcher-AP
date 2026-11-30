@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Patcher-AP - UnityFS Chain Scan (READ-ONLY)

if "%~1"=="" goto :Usage
for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"

where py >nul 2>nul
if not errorlevel 1 goto :UsePy
where python >nul 2>nul
if not errorlevel 1 goto :UsePython

echo [ERROR] Could not find Python ("py" or "python") on PATH.
exit /b 1

:UsePy
py -3 "%PROJECT_ROOT%\scripts\scan_unityfs_chain.py" --file "%~1" %2 %3 %4 %5 %6 %7 %8 %9
exit /b %errorlevel%

:UsePython
python "%PROJECT_ROOT%\scripts\scan_unityfs_chain.py" --file "%~1" %2 %3 %4 %5 %6 %7 %8 %9
exit /b %errorlevel%

:Usage
echo.
echo Usage:
echo   scripts\scan-unityfs-chain.cmd "D:\Games\AzurPromilia_TC\...\somefile.r"
echo.
echo Scans sequential UnityFS bundles at exact declared boundaries.
echo READ-ONLY: the input game file is never modified.
exit /b 2

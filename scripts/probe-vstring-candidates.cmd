@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Patcher-AP - VStringPool Candidate Probe (READ-ONLY)

if "%~1"=="" goto :Usage
if "%~2"=="" goto :Usage
for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"

where py >nul 2>nul
if not errorlevel 1 goto :UsePy
where python >nul 2>nul
if not errorlevel 1 goto :UsePython

echo [ERROR] Could not find Python ("py" or "python") on PATH.
exit /b 1

:UsePy
py -3 "%PROJECT_ROOT%\scripts\probe_vstring_candidates.py" --raw-dir "%~1" --reference-root "%~2" %3 %4 %5 %6 %7 %8 %9
exit /b %errorlevel%

:UsePython
python "%PROJECT_ROOT%\scripts\probe_vstring_candidates.py" --raw-dir "%~1" --reference-root "%~2" %3 %4 %5 %6 %7 %8 %9
exit /b %errorlevel%

:Usage
echo.
echo Usage:
echo   scripts\probe-vstring-candidates.cmd "D:\...\raw_base_package\BundleFiles" "D:\...\ruza-lang-reference"
echo.
echo Probes .r files against the Ruza VStringPool header layout.
echo READ-ONLY: the game files are never modified.
exit /b 2

#requires -Version 5.1
<#
.SYNOPSIS
  Read-only inventory of an Azur Promilia Taiwan / Traditional Chinese PC installation.

.DESCRIPTION
  Reports the selected game directory, likely data directory, executable metadata,
  and names/counts of resource files in known folders. It does not read or write
  game resource contents, modify the game, launch processes, or require elevation.

.EXAMPLE
  .\scripts\inspect-tc-installation.ps1 -GameRoot "D:\Games\AzurPromilia_TC"

.EXAMPLE
  .\scripts\inspect-tc-installation.ps1 -GameRoot "D:\Games\AzurPromilia_TC_game" -OutputPath ".\reports\tc-report.txt"
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$GameRoot,

    [Parameter()]
    [ValidateNotNullOrEmpty()]
    [string]$OutputPath = ".\reports\tc-install-report.txt"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Add-ReportLine {
    param([string]$Text)
    [void]$script:Report.Add($Text)
}

function Get-SafeVersionInfo {
    param([System.IO.FileInfo]$File)
    try {
        $version = $File.VersionInfo
        return "Product='$($version.ProductName)' FileVersion='$($version.FileVersion)' ProductVersion='$($version.ProductVersion)' OriginalFilename='$($version.OriginalFilename)'"
    }
    catch {
        return "VersionInfo unavailable: $($_.Exception.Message)"
    }
}

function Get-RelativePathSafe {
    param([string]$Base, [string]$Path)
    $baseFull = [System.IO.Path]::GetFullPath($Base).TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    $pathFull = [System.IO.Path]::GetFullPath($Path)
    if ($pathFull.StartsWith($baseFull, [System.StringComparison]::OrdinalIgnoreCase)) {
        return $pathFull.Substring($baseFull.Length)
    }
    return $pathFull
}

$script:Report = New-Object 'System.Collections.Generic.List[string]'

try {
    if (-not (Test-Path -LiteralPath $GameRoot -PathType Container)) {
        throw "GameRoot does not exist or is not a directory: $GameRoot"
    }

    $inputRoot = (Resolve-Path -LiteralPath $GameRoot).Path
    $rootItem = Get-Item -LiteralPath $inputRoot

    $knownGameFolder = Join-Path $inputRoot "AzurPromilia_TC_game"
    if ($rootItem.Name -ieq "AzurPromilia_TC_game") {
        $gameDir = $inputRoot
        $installRoot = Split-Path -Parent $inputRoot
    }
    elseif (Test-Path -LiteralPath $knownGameFolder -PathType Container) {
        $gameDir = (Resolve-Path -LiteralPath $knownGameFolder).Path
        $installRoot = $inputRoot
    }
    else {
        $gameDir = $inputRoot
        $installRoot = Split-Path -Parent $inputRoot
    }

    $dataCandidates = @()
    $knownData = Join-Path $gameDir "AzurPromilia_Data"
    if (Test-Path -LiteralPath $knownData -PathType Container) {
        $dataCandidates += (Resolve-Path -LiteralPath $knownData).Path
    }

    if ($dataCandidates.Count -eq 0) {
        $dataCandidates = @(
            Get-ChildItem -LiteralPath $gameDir -Directory -Filter "*_Data" -ErrorAction SilentlyContinue |
                Select-Object -ExpandProperty FullName
        )
    }

    $outputFull = [System.IO.Path]::GetFullPath($OutputPath)
    $gameFullPrefix = [System.IO.Path]::GetFullPath($gameDir).TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    if ($outputFull.StartsWith($gameFullPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "OutputPath must be outside the game directory. Choose a reports folder in the project directory."
    }

    Add-ReportLine "Azur Promilia TC installation inspection"
    Add-ReportLine "Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss K')"
    Add-ReportLine "Inspection mode: READ-ONLY"
    Add-ReportLine ""
    Add-ReportLine "Input path : $inputRoot"
    Add-ReportLine "Game dir   : $gameDir"
    Add-ReportLine "Install dir: $installRoot"

    if ($rootItem.Name -ine "AzurPromilia_TC_game" -and -not (Test-Path -LiteralPath $knownGameFolder -PathType Container)) {
        Add-ReportLine "WARNING: 'AzurPromilia_TC_game' was not found directly under the supplied path. The supplied path is treated as the game directory for inspection."
    }

    Add-ReportLine ""
    Add-ReportLine "DATA DIRECTORIES"
    if ($dataCandidates.Count -eq 0) {
        Add-ReportLine "No '*_Data' directory was found immediately under the selected game directory."
    }
    else {
        foreach ($dataDir in $dataCandidates) {
            Add-ReportLine "Data dir: $dataDir"
            foreach ($relativeFile in @("resources.assets", "sharedassets0.assets", "globalgamemanagers", "globalgamemanagers.assets")) {
                $candidate = Join-Path $dataDir $relativeFile
                if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                    $file = Get-Item -LiteralPath $candidate
                    Add-ReportLine ("  FOUND {0} ({1:N0} bytes)" -f $relativeFile, $file.Length)
                }
                else {
                    Add-ReportLine "  absent: $relativeFile"
                }
            }

            $resourceFolders = @(
                ".res\raw_base_package\BundleFiles",
                ".res\default_package\BundleFiles",
                "StreamingAssets\.res\default_package",
                "StreamingAssets\.res\static_package"
            )

            foreach ($relativeFolder in $resourceFolders) {
                $folder = Join-Path $dataDir $relativeFolder
                if (Test-Path -LiteralPath $folder -PathType Container) {
                    $resourceFiles = @(Get-ChildItem -LiteralPath $folder -File -Filter "*.r" -ErrorAction SilentlyContinue)
                    Add-ReportLine ("  folder {0}: {1} .r file(s)" -f $relativeFolder, $resourceFiles.Count)
                    foreach ($resourceFile in ($resourceFiles | Select-Object -First 15)) {
                        Add-ReportLine ("    {0} ({1:N0} bytes)" -f $resourceFile.Name, $resourceFile.Length)
                    }
                    if ($resourceFiles.Count -gt 15) {
                        Add-ReportLine ("    ... {0} more file(s)" -f ($resourceFiles.Count - 15))
                    }
                }
                else {
                    Add-ReportLine "  folder absent: $relativeFolder"
                }
            }
        }
    }

    Add-ReportLine ""
    Add-ReportLine "EXECUTABLES IN GAME DIRECTORY"
    $gameExecutables = @(Get-ChildItem -LiteralPath $gameDir -File -Filter "*.exe" -ErrorAction SilentlyContinue)
    if ($gameExecutables.Count -eq 0) {
        Add-ReportLine "No executable was found at the top level of the selected game directory."
    }
    foreach ($exe in $gameExecutables) {
        Add-ReportLine ("{0} | {1:N0} bytes | {2}" -f $exe.Name, $exe.Length, (Get-SafeVersionInfo -File $exe))
    }

    Add-ReportLine ""
    Add-ReportLine "POSSIBLE LAUNCHER EXECUTABLES IN INSTALL DIRECTORY"
    if (Test-Path -LiteralPath $installRoot -PathType Container) {
        $launcherExecutables = @(
            Get-ChildItem -LiteralPath $installRoot -File -Filter "*.exe" -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -ne (Join-Path $gameDir $_.Name) }
        )
        if ($launcherExecutables.Count -eq 0) {
            Add-ReportLine "No executable found at the top level of the install directory."
        }
        foreach ($exe in $launcherExecutables) {
            Add-ReportLine ("{0} | {1:N0} bytes | {2}" -f $exe.Name, $exe.Length, (Get-SafeVersionInfo -File $exe))
        }
    }

    Add-ReportLine ""
    Add-ReportLine "NOTES"
    Add-ReportLine "- This report lists file names, sizes, and Windows executable metadata only."
    Add-ReportLine "- No game resource contents were parsed, decrypted, modified, or replaced."
    Add-ReportLine "- A folder layout match does not prove that a patch is compatible with this build."
    Add-ReportLine "- Remove personal directory names before posting this report publicly."

    $outputDirectory = Split-Path -Parent $outputFull
    if ($outputDirectory -and -not (Test-Path -LiteralPath $outputDirectory -PathType Container)) {
        New-Item -ItemType Directory -Path $outputDirectory -Force | Out-Null
    }

    [System.IO.File]::WriteAllLines(
        $outputFull,
        [string[]]$script:Report,
        (New-Object System.Text.UTF8Encoding($false))
    )

    Write-Host "Inspection complete. No game files were changed." -ForegroundColor Green
    Write-Host "Report: $outputFull"
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}

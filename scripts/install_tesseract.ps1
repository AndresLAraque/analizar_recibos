<#
PowerShell helper to download UB-Mannheim Tesseract installer and run it.
Usage: Run this script from an elevated PowerShell prompt if you want the installer to execute.
This script only downloads the installer and prompts before running it.
#>

param(
    [string]$Destination = "$env:USERPROFILE\Downloads",
    [string]$InstallerUrl = 'https://digi.bib.uni-mannheim.de/tesseract/tesseract-5.3.1-setup.exe'
)

$destDir = Resolve-Path -Path $Destination
if (-not (Test-Path -Path $destDir)) {
    New-Item -ItemType Directory -Path $destDir | Out-Null
}

$installerName = Split-Path -Leaf $InstallerUrl
$installerPath = Join-Path $destDir $installerName

Write-Host "Downloading Tesseract installer to: $installerPath" -ForegroundColor Cyan

try {
    Invoke-WebRequest -Uri $InstallerUrl -OutFile $installerPath -UseBasicParsing -ErrorAction Stop
    Write-Host "Download completed." -ForegroundColor Green
} catch {
    Write-Host "Download failed: $_" -ForegroundColor Red
    exit 1
}

Write-Host "Installer saved at: $installerPath"

$run = Read-Host "Run the installer now? (Requires admin) [y/N]"
if ($run -match '^[Yy]') {
    Write-Host "Starting installer..." -ForegroundColor Yellow
    Start-Process -FilePath $installerPath -Verb RunAs
} else {
    Write-Host "Skipped running installer. You can run it manually: $installerPath"
}

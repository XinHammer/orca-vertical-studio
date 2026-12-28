<#
.SYNOPSIS
    One-click installer & launcher for Orca Vertical Studio (Windows 10/11).
    Works identically when run by a human or by an AI coding agent (Orca / Claude Code / Codex / Cursor / Antigravity).
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install.ps1
    powershell -ExecutionPolicy Bypass -File .\install.ps1 -Orientation landscape -Position right -Lang zh -Startup
#>
param(
    [ValidateSet('auto', 'portrait', 'landscape')]
    [string]$Orientation = 'auto',
    [ValidateSet('auto', 'bottom', 'right', 'left', 'full')]
    [string]$Position = 'auto',
    [ValidateSet('zh', 'en')]
    [string]$Lang = 'zh',
    [string]$Monitor = 'auto',
    [switch]$Demo,
    [switch]$ApplyWallpaper,
    [switch]$Startup
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host '[1/5] Checking Python 3.10+...' -ForegroundColor Cyan
$py = (Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1).Source
if (-not $py) {
    throw 'Python 3.10+ not found in PATH. Install Python first (e.g., winget install Python.Python.3.11) and re-run.'
}
Write-Host "      Found: $py"

Write-Host '[2/5] Creating isolated .venv and installing dependencies...' -ForegroundColor Cyan
$venvDir = Join-Path $Root '.venv'
$venvPy  = Join-Path $venvDir 'Scripts\python.exe'
$venvPyw = Join-Path $venvDir 'Scripts\pythonw.exe'
if (-not (Test-Path $venvPy)) {
    & $py -m venv $venvDir
}
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r (Join-Path $Root 'requirements.txt') --quiet
Write-Host '      Dependencies installed (PySide6, psutil, Pillow).'

Write-Host '[3/5] Detecting monitors & Orca runtime...' -ForegroundColor Cyan
Add-Type -AssemblyName System.Windows.Forms
$screens = [System.Windows.Forms.Screen]::AllScreens
$hasPortrait = ($screens | Where-Object { $_.Bounds.Height -gt $_.Bounds.Width } | Measure-Object).Count -gt 0
$resolvedOrient = if ($Orientation -ne 'auto') { $Orientation } elseif ($hasPortrait) { 'portrait' } else { 'landscape' }
$resolvedPos    = if ($Position -ne 'auto') { $Position } elseif ($resolvedOrient -eq 'portrait') { 'bottom' } else { 'right' }

$orcaExe = (Get-Command orca -ErrorAction SilentlyContinue | Select-Object -First 1).Source
$mode = if ($Demo) { 'demo' } elseif ($orcaExe) { 'auto' } else { 'demo' }
Write-Host ("      Monitors: {0} | Layout: {1} ({2}) | Mode: {3}" -f $screens.Count, $resolvedOrient, $resolvedPos, $mode)

Write-Host '[4/5] Generating config.json...' -ForegroundColor Cyan
$cfgPath = Join-Path $Root 'config.json'
if (-not (Test-Path $cfgPath)) {
    $cfg = Get-Content (Join-Path $Root 'config.example.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $cfg.mode = $mode
    $cfg.lang = $Lang
    $cfg.display.monitor = $Monitor
    $cfg.display.orientation = $resolvedOrient
    $cfg.display.dock_position = $resolvedPos
    if ($orcaExe) { $cfg.orca.orca_cli = $orcaExe }
    $cfg | ConvertTo-Json -Depth 10 | Set-Content -Path $cfgPath -Encoding UTF8
    Write-Host "      Created $cfgPath"
} else {
    Write-Host "      Kept existing $cfgPath"
}

if ($ApplyWallpaper) {
    $targetScreen = if ($resolvedOrient -eq 'portrait') {
        $screens | Where-Object { $_.Bounds.Height -gt $_.Bounds.Width } | Select-Object -First 1
    } else {
        $screens | Where-Object { $_.Bounds.Width -ge $_.Bounds.Height } | Select-Object -First 1
    }
    if (-not $targetScreen) { $targetScreen = [System.Windows.Forms.Screen]::PrimaryScreen }
    $wpOut = Join-Path $Root ("generated_wallpaper_{0}.png" -f $resolvedOrient)
    & $venvPy (Join-Path $Root 'generate_wallpaper.py') --orientation $resolvedOrient --width $targetScreen.Bounds.Width --height $targetScreen.Bounds.Height --out $wpOut
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root 'apply_wallpaper.ps1') -WallpaperPath $wpOut -MonitorMode $resolvedOrient
}

if ($Startup) {
    $startupDir = [Environment]::GetFolderPath('Startup')
    $lnkPath = Join-Path $startupDir 'OrcaVerticalStudio.lnk'
    $sh = New-Object -ComObject WScript.Shell
    $sc = $sh.CreateShortcut($lnkPath)
    $sc.TargetPath = $venvPyw
    $sc.Arguments = ('"{0}"' -f (Join-Path $Root 'orca_vertical_studio.pyw'))
    $sc.WorkingDirectory = $Root
    $sc.Save()
    Write-Host "      Added Windows Startup shortcut: $lnkPath"
}

Write-Host '[5/5] Launching Desktop-Pinned Studio...' -ForegroundColor Green
$argList = @('"{0}"' -f (Join-Path $Root 'orca_vertical_studio.pyw'), '--lang', $Lang, '--orientation', $resolvedOrient, '--position', $resolvedPos)
if ($Demo) { $argList += '--demo' }
Start-Process -FilePath $venvPyw -ArgumentList $argList -WorkingDirectory $Root
Write-Host 'Done! Orca Vertical Studio is now pinned cleanly to your desktop.' -ForegroundColor Green

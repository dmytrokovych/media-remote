# Media Remote installer: finds (or installs) Python 3.11+, creates .venv, installs dependencies.
# Runs per-user; no administrator rights required.
param([switch]$NoPrompt)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root '.venv'
$VenvPython = Join-Path $Venv 'Scripts\python.exe'

function Write-Step($text) { Write-Host "==> $text" -ForegroundColor Cyan }

function Test-Python($exe, [string[]]$pyArgs) {
    try {
        & $exe @pyArgs -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } catch { return $false }
}

function Find-Python {
    $candidates = @(
        @('py', '-3.13'), @('py', '-3.12'), @('py', '-3.11'), @('py', '-3'), @('python'),
        @("$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"),
        @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"),
        @("$env:LOCALAPPDATA\Programs\Python\Python311\python.exe")
    )
    foreach ($c in $candidates) {
        $exe = $c[0]
        $pyArgs = @($c | Select-Object -Skip 1)
        if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
        if (Test-Python $exe $pyArgs) {
            $found = @($exe) + $pyArgs
            return , $found
        }
    }
    return $null
}

Write-Host ''
Write-Host 'Media Remote setup' -ForegroundColor White
Write-Host ''

if (-not (Test-Path $VenvPython)) {
    Write-Step 'Looking for Python 3.11 or newer'
    $python = Find-Python
    if (-not $python) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            Write-Host 'Python 3.11+ was not found. Install it from https://www.python.org/downloads/ and run this again.' -ForegroundColor Red
            exit 1
        }
        Write-Step 'Installing Python 3.12 for the current user with winget'
        winget install --exact --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        $python = Find-Python
        if (-not $python) {
            Write-Host 'Python was installed but not found yet. Close this window and run install.bat again.' -ForegroundColor Yellow
            exit 1
        }
    }
    $exe = $python[0]
    $pyArgs = @($python | Select-Object -Skip 1)
    Write-Step "Creating virtual environment with $($python -join ' ')"
    & $exe @pyArgs -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
}

Write-Step 'Installing dependencies'
& $VenvPython -m pip install --disable-pip-version-check --quiet --upgrade pip
& $VenvPython -m pip install --disable-pip-version-check --quiet -r (Join-Path $Root 'backend\requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check your internet connection and try again.' }

# Make "python -m media_remote" work from anywhere inside the venv (used by autostart).
$sitePackages = & $VenvPython -c "import sysconfig; print(sysconfig.get_paths()['purelib'])"
Set-Content -Path (Join-Path $sitePackages 'media_remote.pth') -Value (Join-Path $Root 'backend') -Encoding Ascii

if (-not (Test-Path (Join-Path $Root 'backend\media_remote\static\index.html'))) {
    Write-Host 'The web interface is not built. Run "npm install" and "npm run build" in the frontend folder.' -ForegroundColor Yellow
}

& $VenvPython -c "import media_remote.app"
if ($LASTEXITCODE -ne 0) { throw 'Installation check failed.' }
Write-Step 'Installed successfully'

if (-not $NoPrompt) {
    $answer = Read-Host 'Start Media Remote automatically when you sign in to Windows? [y/N]'
    if ($answer -match '^[yY]') { & $VenvPython -m media_remote --enable-autostart }
}

Write-Host ''
Write-Host 'Run start.bat to launch Media Remote.' -ForegroundColor Green
Write-Host 'On first launch Windows Firewall may ask for access: allow it on PRIVATE networks only.'
Write-Host ''

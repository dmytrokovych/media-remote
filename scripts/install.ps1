# Media Remote installer: finds (or installs) Python 3.11+, creates .venv, installs dependencies.
# Runs per-user; no administrator rights required.
# Saved as UTF-8 with BOM so that Windows PowerShell 5.1 reads the Ukrainian text correctly.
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
Write-Host 'Встановлення Media Remote' -ForegroundColor White
Write-Host ''

if (-not (Test-Path $VenvPython)) {
    Write-Step 'Пошук Python 3.11 або новішого'
    $python = Find-Python
    if (-not $python) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            Write-Host 'Python 3.11+ не знайдено. Встановіть його з https://www.python.org/downloads/ і запустіть install.bat ще раз.' -ForegroundColor Red
            exit 1
        }
        Write-Step 'Встановлення Python 3.12 для поточного користувача (winget)'
        winget install --exact --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        $python = Find-Python
        if (-not $python) {
            Write-Host 'Python встановлено, але він ще недоступний. Закрийте це вікно і запустіть install.bat ще раз.' -ForegroundColor Yellow
            exit 1
        }
    }
    $exe = $python[0]
    $pyArgs = @($python | Select-Object -Skip 1)
    Write-Step "Створення віртуального середовища ($($python -join ' '))"
    & $exe @pyArgs -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw 'Не вдалося створити віртуальне середовище.' }
}

Write-Step 'Встановлення залежностей'
& $VenvPython -m pip install --disable-pip-version-check --quiet --upgrade pip
& $VenvPython -m pip install --disable-pip-version-check --quiet -r (Join-Path $Root 'backend\requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Не вдалося встановити залежності. Перевірте підключення до інтернету і спробуйте ще раз.' }

# Make "python -m media_remote" work from anywhere inside the venv (used by autostart).
$sitePackages = & $VenvPython -c "import sysconfig; print(sysconfig.get_paths()['purelib'])"
Set-Content -Path (Join-Path $sitePackages 'media_remote.pth') -Value (Join-Path $Root 'backend') -Encoding Ascii

if (-not (Test-Path (Join-Path $Root 'backend\media_remote\static\index.html'))) {
    Write-Host 'Інтерфейс пульта не зібрано. Виконайте "npm install" і "npm run build" у теці frontend.' -ForegroundColor Yellow
}

& $VenvPython -c "import media_remote.app"
if ($LASTEXITCODE -ne 0) { throw 'Перевірка встановлення не пройшла.' }
Write-Step 'Встановлено успішно'

if (-not $NoPrompt) {
    $answer = Read-Host 'Запускати пульт і домашній екран автоматично після входу у Windows? [Т/н]'
    if ($answer -notmatch '^\s*[nNнН]') { & $VenvPython -m media_remote --enable-autostart }
}

Write-Host ''
Write-Host 'Запустіть start.bat, щоб увімкнути пульт.' -ForegroundColor Green
Write-Host 'Під час першого запуску Брандмауер Windows може запитати дозвіл: дозвольте доступ лише в ПРИВАТНИХ мережах.'
$homeUrl = & $VenvPython -c "from media_remote.dashboard import page_url; print(page_url())"
if ($LASTEXITCODE -eq 0 -and $homeUrl) {
    Write-Host ''
    Write-Host 'Щоб домашній екран відкривався і тоді, коли ви самі запускаєте Chrome (один раз):'
    Write-Host '  Chrome -> Налаштування -> Під час запуску -> Відкривати певну сторінку або набір сторінок -> Додати нову сторінку:'
    Write-Host "  $homeUrl" -ForegroundColor Cyan
    Write-Host '  Зайва копія домашнього екрана після входу у Windows закривається сама (див. README).'
}
Write-Host ''

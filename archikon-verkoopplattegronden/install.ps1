# Installeert de skill voor alle projecten van deze gebruiker. Start in PowerShell:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
$ErrorActionPreference = 'Stop'
$src  = $PSScriptRoot
$dest = Join-Path $HOME '.claude\skills\archikon-verkoopplattegronden'

Write-Host "1. Skill kopieren naar $dest"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
if ((Resolve-Path $src).Path -ne (Resolve-Path $dest).Path) {
    Get-ChildItem -LiteralPath $src -Force | Where-Object { $_.Name -ne '.venv' -and $_.Name -ne '__pycache__' -and $_.Name -notlike 'Archikon-*' } | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $dest -Recurse -Force }
}

Write-Host '2. Python-omgeving maken'
$launcher = $null
foreach ($try in @(@('py','-3'), @('python'), @('python3'))) {
    $exe = $try[0]
    $pre = @($try | Select-Object -Skip 1)
    if (Get-Command $exe -ErrorAction SilentlyContinue) {
        & $exe @pre -c "import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { $launcher = $try; break }
    }
}
if (-not $launcher) { throw 'Python 3.11 of nieuwer ontbreekt. Installeer Python via https://www.python.org/downloads/ en start dit script opnieuw.' }
$exe = $launcher[0]
$pre = @($launcher | Select-Object -Skip 1)
$venv = Join-Path $dest '.venv'
& $exe @pre -m venv $venv
if ($LASTEXITCODE -ne 0) { throw 'Aanmaken van de Python-omgeving is mislukt.' }
$py = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $py)) { $py = Join-Path $venv 'bin/python' }
& $py -m pip install --quiet --disable-pip-version-check -r (Join-Path $dest 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Installeren van de pakketten is mislukt.' }

Write-Host '3. Lokale proef met de voorbeeldplattegrond (er wordt niets verzonden)'
$proef = Join-Path ([IO.Path]::GetTempPath()) 'archikon-proef'
& $py (Join-Path $dest 'render.py') (Join-Path $dest 'voorbeeld\voorbeeld.pdf') --out $proef
if ($LASTEXITCODE -ne 0) { throw 'De lokale proef is mislukt.' }

Write-Host '4. Google API-key'
$key = [Environment]::GetEnvironmentVariable('GEMINI_API_KEY', 'User')
if (-not $key) { $key = $env:GEMINI_API_KEY }
if (-not $key) {
    $secure = Read-Host 'Plak uw Google API-key (invoer blijft onzichtbaar, Enter om over te slaan)' -AsSecureString
    $key = [Net.NetworkCredential]::new('', $secure).Password.Trim()
    if ($key) {
        [Environment]::SetEnvironmentVariable('GEMINI_API_KEY', $key, 'User')
        Write-Host '   Opgeslagen als gebruikersvariabele GEMINI_API_KEY.'
    }
} else {
    Write-Host '   GEMINI_API_KEY is al ingesteld.'
}

if ($key) {
    Write-Host '5. Gratis verbindingstest met Google (er wordt geen beeld gemaakt)'
    $env:GEMINI_API_KEY = $key
    & $py (Join-Path $dest 'render.py') --check
} else {
    Write-Host '5. Verbindingstest overgeslagen: geen sleutel ingesteld.'
}
$key = $null
Write-Host ''
Write-Host 'Klaar. Sluit Claude Code volledig af en start opnieuw. Typ daarna /archikon-verkoopplattegronden in een project.'

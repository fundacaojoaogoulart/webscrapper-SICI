param([string]$Endereco = '127.0.0.1:8000')

$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
$python = Join-Path $raiz '.venv-docs\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Prepare .venv-docs conforme o README.' }
Push-Location $raiz
try {
    & $python -m mkdocs serve --dev-addr $Endereco
    if ($LASTEXITCODE -ne 0) { throw "MkDocs encerrou com codigo $LASTEXITCODE" }
} finally {
    Pop-Location
}

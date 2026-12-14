$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
$python = Join-Path $raiz '.venv-docs\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Prepare .venv-docs conforme o README.' }
& $python "$PSScriptRoot\docs-update.py" validate
if ($LASTEXITCODE -ne 0) { throw "Validacao falhou: codigo $LASTEXITCODE" }

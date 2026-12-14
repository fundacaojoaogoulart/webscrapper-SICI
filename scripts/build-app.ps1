param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('http', 'selenium')][string]$Modo,
    [string]$Python,
    [string]$DistPath,
    [string]$WorkPath
)

$ErrorActionPreference = 'Stop'
$raiz = Split-Path $PSScriptRoot -Parent
if (-not $Python) {
    $Python = if ($Modo -eq 'http') { Join-Path $raiz '.venv-http\Scripts\python.exe' } else { 'python' }
}
if (-not $DistPath) { $DistPath = Join-Path $raiz "dist\$Modo" }
if (-not $WorkPath) { $WorkPath = Join-Path $raiz "build\$Modo" }

Push-Location $raiz
try {
    $nome = if ($Modo -eq 'http') { 'Webscraper SICI HTTP' } else { 'Webscraper SICI' }
    $entrada = if ($Modo -eq 'http') { 'painel_http.py' } else { 'painel_principal.py' }
    $argumentos = @(
        '-m', 'PyInstaller', '--clean', '--onedir', '--windowed', '--noconfirm',
        '--paths', "$raiz\src", '--specpath', $WorkPath,
        '--distpath', $DistPath, '--workpath', $WorkPath, '--name', $nome,
        '--collect-all', 'sklearn', '--collect-all', 'scipy',
        '--hidden-import', 'joblib',
        '--add-data', "$raiz\resources\templates\MFE_Base.xlsx;.",
        '--add-data', "$raiz\config.txt;.",
        '--icon', "$raiz\resources\icons\icon.ico"
    )
    if ($Modo -eq 'http') {
        $argumentos += @(
            '--collect-submodules', 'scipy._external.array_api_compat.numpy',
            '--hidden-import', 'modelo_areas',
            '--add-data', "$raiz\resources\models\http;modelo_http"
        )
    } else {
        $argumentos += @(
            '--collect-all', 'selenium',
            '--add-data', "$raiz\resources\models\legado\model_fjg.pkl;.",
            '--add-data', "$raiz\resources\models\legado\vectorizer_fjg.pkl;."
        )
    }
    $argumentos += (Join-Path $raiz $entrada)
    & $Python @argumentos
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou: codigo $LASTEXITCODE" }
    $destino = Join-Path $DistPath $nome
    Copy-Item -LiteralPath 'config.txt', 'resources\templates\MFE_Base.xlsx' -Destination $destino -Force
    foreach ($arquivo in @("$nome.exe", 'config.txt', 'MFE_Base.xlsx', '_internal')) {
        if (-not (Test-Path (Join-Path $destino $arquivo))) { throw "Recurso ausente: $arquivo" }
    }
    Write-Output "Pacote pronto: $destino"
} finally {
    Pop-Location
}

param([string]$Python, [string]$DistPath, [string]$WorkPath)

& "$PSScriptRoot\build-app.ps1" -Modo http @PSBoundParameters

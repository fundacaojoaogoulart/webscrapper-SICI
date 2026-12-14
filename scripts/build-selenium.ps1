param([string]$Python, [string]$DistPath, [string]$WorkPath)

& "$PSScriptRoot\build-app.ps1" -Modo selenium @PSBoundParameters

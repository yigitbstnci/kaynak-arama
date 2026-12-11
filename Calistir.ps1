$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'calistir.py'
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py $scriptPath @args
    exit $LASTEXITCODE
}
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python $scriptPath @args
    exit $LASTEXITCODE
}
Write-Error 'Python bulunamadı. Önce Kur.ps1 dosyasını çalıştırın.'

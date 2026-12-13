$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'kurulum.py'
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($version in @('-3.13', '-3.12')) {
        $available = $false
        try {
            & py $version -c 'import sys; raise SystemExit(0)' 2>$null
            $available = ($LASTEXITCODE -eq 0)
        } catch {
            $available = $false
        }
        if ($available) {
            & py $version $scriptPath @args
            exit $LASTEXITCODE
        }
    }
}
if (Get-Command python -ErrorAction SilentlyContinue) {
    & python $scriptPath @args
    exit $LASTEXITCODE
}
Write-Error 'Python 3.12 veya 3.13 gerekiyor: https://www.python.org/downloads/'

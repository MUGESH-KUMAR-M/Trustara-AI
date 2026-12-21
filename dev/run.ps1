# Trustara AI - start backend + frontend together.
#   .\dev\run.ps1          normal start
#   .\dev\run.ps1 -Build   rebuild the frontend first
param([switch]$Build)

$ErrorActionPreference = "Stop"
# This script lives in dev/; $root is the repository root
$root = Split-Path -Parent $PSScriptRoot

# Generate a SECRET_KEY once; the backend refuses to start in production without one.
$envFile = Join-Path $root ".env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $root ".env.example") $envFile
    $bytes = New-Object byte[] 48
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $key = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+','-').Replace('/','_')
    (Get-Content $envFile) -replace '^SECRET_KEY=$', "SECRET_KEY=$key" | Set-Content $envFile -Encoding utf8
    Write-Host "Created .env with a fresh SECRET_KEY" -ForegroundColor Green
}
Get-Content $envFile | Where-Object { $_ -match '^\s*[^#].*=' } | ForEach-Object {
    $k, $v = $_ -split '=', 2
    Set-Item -Path "Env:$($k.Trim())" -Value $v.Trim()
}

$py = Join-Path $root "backend\venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

$lan = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -match '^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)' } |
        Select-Object -First 1).IPAddress

Write-Host "`nBackend  -> http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "Frontend -> http://localhost:3000"        -ForegroundColor Cyan
if ($lan) { Write-Host "On LAN   -> http://${lan}:3000" -ForegroundColor DarkCyan }
Write-Host ""

$api = Start-Process -PassThru -NoNewWindow -FilePath $py `
    -ArgumentList "-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--reload" `
    -WorkingDirectory (Join-Path $root "backend")

try {
    Push-Location (Join-Path $root "frontend")
    # Deliberately NOT setting NEXT_PUBLIC_API_URL: leaving it unset lets the
    # frontend derive the API host from window.location, so opening the app at
    # this machine's LAN address (or from a phone) reaches this backend rather
    # than the viewing device's own localhost.
    Remove-Item Env:NEXT_PUBLIC_API_URL -ErrorAction SilentlyContinue
    if ($Build) { npm run build }
    npm run dev
}
finally {
    Pop-Location
    if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
    Write-Host "`nStopped." -ForegroundColor Yellow
}

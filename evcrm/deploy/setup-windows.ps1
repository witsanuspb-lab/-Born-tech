# zeekr-pach / evcrm: set up (or update) the website on this Windows computer.
# Needs: Docker Desktop running. Cloudflare Tunnel token ready (Zero Trust > Networks > Tunnels).
#
# Open PowerShell and paste:
#   irm https://raw.githubusercontent.com/witsanuspb-lab/-Born-tech/claude/vibrant-turing-jg1hs9/evcrm/deploy/setup-windows.ps1 | iex
#
# Installs to C:\Users\<you>\zeekr-pach\evcrm (not Documents: OneDrive would sync the passwords).
# Run it again any time to update to the latest code: the existing .env (passwords, tunnel token)
# and the database are kept.

$ErrorActionPreference = "Stop"
$Branch = "claude/vibrant-turing-jg1hs9"
$ZipUrl = "https://github.com/witsanuspb-lab/-Born-tech/archive/refs/heads/$Branch.zip"
$Target = Join-Path $env:USERPROFILE "zeekr-pach"
$App    = Join-Path $Target "evcrm"

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }

Step "Checking Docker Desktop"
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Desktop is not running. Open Docker Desktop, wait for 'Engine running', then run this again." -ForegroundColor Yellow
    return
}

Step "Downloading the code"
$tmp = Join-Path $env:TEMP "zeekr-pach-src"
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
New-Item -ItemType Directory -Path $tmp | Out-Null
$zip = Join-Path $tmp "src.zip"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri $ZipUrl -OutFile $zip -UseBasicParsing
Expand-Archive -Path $zip -DestinationPath $tmp -Force
$src = Get-ChildItem -Path $tmp -Directory | Select-Object -First 1

# keep the existing settings file (passwords + tunnel token) when updating
$envBackup = Join-Path $tmp "env.backup"
$envFile = Join-Path $App ".env"
if (Test-Path $envFile) { Copy-Item $envFile $envBackup -Force }

Set-Location $env:USERPROFILE   # never stand inside the folder being replaced
if (Test-Path $envFile) {
    Step "Stopping the running website for the update (data is kept)"
    Push-Location $App
    docker compose -f docker-compose.yml -f docker-compose.tunnel.yml down
    Pop-Location
}
New-Item -ItemType Directory -Path $Target -Force | Out-Null
if (Test-Path $App) { Remove-Item $App -Recurse -Force }
Copy-Item -Path (Join-Path $src.FullName "evcrm") -Destination $App -Recurse
if (Test-Path $envBackup) { Copy-Item $envBackup $envFile -Force }
Set-Location $App
Write-Host "Code is in $App"

if (-not (Test-Path $envFile)) {
    Step "Creating the settings file (.env)"
    Write-Host "It asks for the domain (press Enter for zeekr-pach.borntech.online), the shop phone, and the Cloudflare Tunnel token."
    docker run --rm -it -v "${App}:/app" -w /app python:3.12-slim sh -c "pip install -q --root-user-action=ignore bcrypt && python deploy/make_env.py"
    if (-not (Test-Path $envFile)) {
        Write-Host "No .env was created, stopping. Run this script again when the tunnel token is ready." -ForegroundColor Yellow
        return
    }
}

Step "Building and starting the website (first time: 5-10 minutes)"
docker compose -f docker-compose.yml -f docker-compose.tunnel.yml up -d --build
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker could not start the website. Send the messages above to Claude." -ForegroundColor Red
    return
}

Step "Waiting for the system to be ready"
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    docker compose -f docker-compose.yml -f docker-compose.tunnel.yml exec -T api python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" *> $null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 3
}
docker compose -f docker-compose.yml -f docker-compose.tunnel.yml ps

$domain = (Select-String -Path $envFile -Pattern '^DOMAIN=(.+)$').Matches[0].Groups[1].Value
Write-Host ""
Write-Host "================================================================" -ForegroundColor Green
if ($ready) { Write-Host " The website is running." -ForegroundColor Green } else { Write-Host " Still starting; check again in a minute." -ForegroundColor Yellow }
Write-Host " Website : https://$domain"
Write-Host " Admin   : https://$domain/admin   (user: admin, password: ADMIN_PASSWORD in $envFile)"
Write-Host " Keep this computer on and Docker Desktop running. Update later: run this same command again."
Write-Host "================================================================" -ForegroundColor Green
Start-Process "https://$domain"

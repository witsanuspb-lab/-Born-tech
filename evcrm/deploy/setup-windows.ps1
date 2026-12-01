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
# Windows PowerShell 5.1 turns a redirected native stderr line into a terminating error when
# $ErrorActionPreference is Stop. Run quiet probes with Continue and return only the exit code.
function Quiet([scriptblock]$cmd) {
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & $cmd *> $null; return $LASTEXITCODE } finally { $ErrorActionPreference = $old }
}
function Lines([scriptblock]$cmd) {   # stdout lines of a native command, stderr dropped
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { return @(& $cmd 2>$null) } finally { $ErrorActionPreference = $old }
}

Step "Checking Docker Desktop"
if ((Quiet { docker info }) -ne 0) {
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
# Replace the folder's CONTENTS, not the folder itself: a PowerShell or Explorer window that is
# still open inside it would make removing the folder fail ("being used by another process").
New-Item -ItemType Directory -Path $App -Force | Out-Null
Get-ChildItem -Path $App -Force | Remove-Item -Recurse -Force
Copy-Item -Path (Join-Path $src.FullName "evcrm\*") -Destination $App -Recurse -Force
if (Test-Path $envBackup) { Copy-Item $envBackup $envFile -Force }
Set-Location $App
Write-Host "Code is in $App"

if (-not (Test-Path $envFile)) {
    Step "Creating the settings file (.env)"
    # Questions are asked by PowerShell itself: pasting into a hidden prompt inside `docker run -it`
    # does not work reliably on Windows. The answers are passed to make_env.py as EVCRM_* variables.
    if (-not $env:EVCRM_DOMAIN) { $env:EVCRM_DOMAIN = "zeekr-pach.borntech.online" }
    Write-Host "Website address: $($env:EVCRM_DOMAIN)"
    if ($null -eq $env:EVCRM_SHOP_PHONE) {
        $phone = Read-Host "Shop phone shown on the website (optional, Enter to skip)"
        if ($phone) { $env:EVCRM_SHOP_PHONE = $phone }
    }
    while (-not $env:EVCRM_TUNNEL_TOKEN) {
        $sec = Read-Host "Paste the Cloudflare Tunnel token (right-click to paste; it shows as *****), then Enter" -AsSecureString
        $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
        $plain = @($plain -split '\s+' | Where-Object { $_ })[-1]   # a whole "cloudflared ... eyJ..." line works too
        if ($plain -like 'eyJ*') { $env:EVCRM_TUNNEL_TOKEN = $plain }
        else { Write-Host "That is not a tunnel token (it starts with eyJ). Copy it again from Cloudflare > Tunnels > zeekr-pach and paste." -ForegroundColor Yellow }
    }
    docker run --rm -e EVCRM_TUNNEL_TOKEN -e EVCRM_DOMAIN -e EVCRM_SHOP_PHONE -e EVCRM_SHOP_NAME -v "${App}:/app" -w /app python:3.12-slim sh -c "pip install -q --root-user-action=ignore --disable-pip-version-check bcrypt && python deploy/make_env.py"
    Remove-Item Env:EVCRM_TUNNEL_TOKEN -ErrorAction SilentlyContinue
    if (-not (Test-Path $envFile)) {
        Write-Host "No .env was created, stopping. Run this script again when the tunnel token is ready." -ForegroundColor Yellow
        return
    }
}

# a cloudflared started by hand (docker run ... tunnel run) for the same tunnel would take half the
# traffic and answer 502: stop it, the stack runs its own cloudflared next to caddy
$strays = Lines { docker ps -q --filter "ancestor=cloudflare/cloudflared:latest" --filter "label=com.docker.compose.project=evcrm" }
$all = Lines { docker ps -q --filter "ancestor=cloudflare/cloudflared:latest" }
$standalone = @($all | Where-Object { $strays -notcontains $_ })
if ($standalone.Count -gt 0) {
    Step "Stopping cloudflared containers started by hand (they would split the tunnel traffic)"
    docker stop $standalone | Out-Null
}

# installs made before the rename still carry the old default name in .env: move them to the new one
if (-not $env:EVCRM_SHOP_NAME -and (Test-Path $envFile) -and (Select-String -Path $envFile -Pattern '^SHOP_NAME=BORN TECH EV\s*$' -Quiet)) {
    $env:EVCRM_SHOP_NAME = "ZEEKR SRINAKARIN BY PACH"
}
if ($env:EVCRM_SHOP_NAME -and (Test-Path $envFile)) {
    Step "Shop name: $($env:EVCRM_SHOP_NAME)"
    $lines = [IO.File]::ReadAllLines($envFile) | ForEach-Object {
        if ($_ -match '^(SHOP_NAME|EMAIL_FROM_NAME)=') { "$($Matches[1])=$($env:EVCRM_SHOP_NAME)" } else { $_ }
    }
    [IO.File]::WriteAllLines($envFile, $lines, (New-Object Text.UTF8Encoding $false))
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
    if ((Quiet { docker compose -f docker-compose.yml -f docker-compose.tunnel.yml exec -T api python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" }) -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 3
}
docker compose -f docker-compose.yml -f docker-compose.tunnel.yml ps

$domain = (Select-String -Path $envFile -Pattern '^DOMAIN=(.+)$').Matches[0].Groups[1].Value
Write-Host ""
Write-Host "================================================================" -ForegroundColor Green
if ($ready) { Write-Host " The website is running." -ForegroundColor Green } else { Write-Host " Still starting; check again in a minute." -ForegroundColor Yellow }
Write-Host " Website : https://$domain"
Write-Host " Admin   : https://$domain/admin   (user: admin, password: ADMIN_PASSWORD in $envFile)"
Write-Host " Backups : $Target\backups  (every night 02:30, kept 14 days; copy them to another disk too)"
Write-Host " Keep this computer on and Docker Desktop running. Update later: run this same command again."
Write-Host "================================================================" -ForegroundColor Green
Start-Process "https://$domain"

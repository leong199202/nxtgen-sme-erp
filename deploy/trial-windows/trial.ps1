# NxtGen SME ERP: trial on a Windows PC. Started by the .bat files next to this one.
#   trial.ps1 start | stop | reset
# Everything it creates is made-up demo data inside Docker. It never touches your own files.
param([ValidateSet('start','stop','reset')][string]$Action = 'start')
$ErrorActionPreference = 'Stop'
$here  = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo  = Split-Path -Parent (Split-Path -Parent $here)
$envf  = Join-Path $here '.env'
$comp  = Join-Path $repo 'deploy\office-pc\compose.yml'
$port  = 8080
$site  = 'erp.localhost'

function Say($t)  { Write-Host ''; Write-Host $t -ForegroundColor Cyan }
function Ok($t)   { Write-Host "  OK  $t" -ForegroundColor Green }
function Stop-Here($t) { Write-Host ''; Write-Host "STOPPED: $t" -ForegroundColor Red; Read-Host 'Press Enter to close'; exit 1 }
function Dc { & docker compose -p nxtgen-trial --env-file $envf -f $comp @args; if ($LASTEXITCODE) { throw "docker compose $($args -join ' ') failed" } }

function Wait-Docker {
  if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Start-Process 'https://www.docker.com/products/docker-desktop/'
    Stop-Here "Docker Desktop is not installed yet. A download page has opened: install it, restart the PC if it asks, then double-click Start again."
  }
  & docker info *> $null
  if ($LASTEXITCODE) {
    Say 'Starting Docker Desktop (about a minute)...'
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $exe) { Start-Process $exe }
    for ($i = 0; $i -lt 60; $i++) { Start-Sleep 5; & docker info *> $null; if (-not $LASTEXITCODE) { break } }
    & docker info *> $null
    if ($LASTEXITCODE) { Stop-Here 'Docker did not start. Open Docker Desktop yourself, wait until it says it is running, then try again.' }
  }
  Ok 'Docker is running'
}

try {
  if ($Action -eq 'stop') {
    Wait-Docker
    if (Test-Path $envf) { Dc stop }
    Write-Host 'The trial is stopped. Your trial data is kept. Double-click Start to carry on.'
    Start-Sleep 3; exit 0
  }
  if ($Action -eq 'reset') {
    Wait-Docker
    $a = Read-Host 'This deletes the trial and all its demo data and starts clean next time. Type YES to continue'
    if ($a -ne 'YES') { exit 0 }
    if (Test-Path $envf) { Dc down -v }
    Remove-Item $envf -ErrorAction SilentlyContinue
    Write-Host 'Deleted. Double-click Start for a fresh trial.'; Start-Sleep 3; exit 0
  }

  Say 'NxtGen SME ERP trial'
  Wait-Docker
  $free = (Get-PSDrive -Name ((Get-Location).Drive.Name)).Free / 1GB
  if ($free -lt 15) { Stop-Here "Only $([int]$free) GB free on this drive. The trial needs about 15 GB." }

  if (-not (Test-Path $envf)) {
    $chars = (48..57) + (65..90) + (97..122)
    function Rand($n) { -join ($chars | Get-Random -Count $n | ForEach-Object { [char]$_ }) }
    @(
      "SITE_NAME=$site", "HTTP_PORT=$port", "ERP_IMAGE=nxtgen-erp:trial",
      "DB_ROOT_PASSWORD=$(Rand 24)", "ADMIN_PASSWORD=$(Rand 10)", "TUNNEL_TOKEN="
    ) | Set-Content -Encoding ascii $envf
  }
  $cfg = @{}; Get-Content $envf | ForEach-Object { if ($_ -match '^([^=#]+)=(.*)$') { $cfg[$Matches[1]] = $Matches[2] } }

  Say 'Building the system (first time: 10 to 20 minutes, needs internet)'
  & docker build -q -f (Join-Path $repo 'deploy\office-pc\Containerfile') -t nxtgen-erp:trial $repo
  if ($LASTEXITCODE) { throw 'docker build failed' }
  Ok 'Built'

  Say 'Starting'
  Dc up -d --remove-orphans
  Ok 'Started'

  Say 'Setting up the trial company (first time: about 5 minutes)'
  $sh = (Get-Content -Raw (Join-Path $here 'trial-setup.sh')) -replace "`r", ''
  $sh | & docker compose -p nxtgen-trial --env-file $envf -f $comp exec -T backend bash -s -- $site $cfg['ADMIN_PASSWORD'] $cfg['DB_ROOT_PASSWORD'] $port
  if ($LASTEXITCODE) { throw 'The trial setup step failed' }
  Dc restart frontend

  Say 'Waiting for the page to answer'
  $up = $false
  for ($i = 0; $i -lt 40; $i++) {
    try { if ((Invoke-WebRequest "http://localhost:$port/api/method/ping" -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200) { $up = $true; break } } catch {}
    Start-Sleep 3
  }
  if (-not $up) { Stop-Here "The system did not answer on http://localhost:$port. Close this window and try Start again." }

  try { Start-Process "http://localhost:$port/login" } catch {}
  Write-Host ''
  Write-Host '  READY. Your browser has opened the sign-in page.' -ForegroundColor Green
  Write-Host '    User:      Administrator'
  Write-Host "    Password:  $($cfg['ADMIN_PASSWORD'])"
  Write-Host "  Setup guide:  http://localhost:$port/start"
  Write-Host "  Floor app:    http://localhost:$port/floor   (demo PINs: Aung 4826, Sita 5937, Rahim 6048, Siti 7159)"
  Write-Host '  To stop: double-click Stop-ERP-Trial. See READ-ME-FIRST.txt.'
  Write-Host ''
  Read-Host 'You can close this window now. Press Enter'
} catch {
  Stop-Here $_.Exception.Message
}

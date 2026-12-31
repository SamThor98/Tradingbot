# Keeps the local operator dashboard (https://127.0.0.1:8182) running.
# Single instance via mutex. Extra launches exit immediately.
# Does not place orders. Restarts start_local_dashboard.py when /api/health fails.

$ErrorActionPreference = 'Continue'
$Dir = 'D:\TradingBot\schwab_skill'
$Py  = 'C:\Users\Sam Thoresen\AppData\Local\Programs\Python\Python312\python.exe'
$Health = 'https://127.0.0.1:8182/api/health'
$created = $false
$mutex = New-Object System.Threading.Mutex($true, 'Global\TradingBotDashboardWrapper', [ref]$created)
if (-not $created) { exit 0 }
New-Item -ItemType Directory -Force (Join-Path $Dir 'logs') | Out-Null
$wlog = Join-Path $Dir 'logs\dashboard_wrapper.log'
function Log($m) { Add-Content $wlog "$(Get-Date -Format s) [dashboard-wrapper $PID] $m" }
function Test-Dashboard {
  try {
    $out = & curl.exe -k -sS --max-time 8 $Health 2>$null
    return ($out -match '"ok"\s*:\s*true') -or ($out -match '"status"\s*:\s*"ok"')
  } catch {
    return $false
  }
}
function Get-DashboardPid {
  $rows = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
    $_.CommandLine -match 'start_local_dashboard\.py|uvicorn.+webapp\.main:app' -and $_.CommandLine -match '8182'
  }
  if ($rows) { return @($rows)[0].ProcessId }
  $listen = & netstat -ano | Select-String ':8182\s+.+LISTENING'
  if ($listen) {
    $parts = ($listen[0].ToString() -split '\s+') | Where-Object { $_ }
    return [int]$parts[-1]
  }
  return $null
}
# start_local_dashboard.py --dashboard-reload writes this file just before it
# stops the old web process. A normal start here would kill the new one.
$ReloadMarker = Join-Path $Dir 'artifacts\ops_automation\dashboard_reload.txt'
function Test-ReloadInProgress {
  $marker = Get-Item $ReloadMarker -ErrorAction SilentlyContinue
  return [bool]($marker -and ((Get-Date) - $marker.LastWriteTime).TotalSeconds -lt 180)
}
Log 'dashboard wrapper started'
$lastBeat = Get-Date
while ($true) {
  $alive = Test-Dashboard
  $pidNow = Get-DashboardPid
  if ($alive) {
    if (((Get-Date) - $lastBeat).TotalMinutes -ge 5) {
      Log "heartbeat: dashboard healthy pid=$pidNow"
      $lastBeat = Get-Date
    }
    Start-Sleep -Seconds 15
    continue
  }
  if (Test-ReloadInProgress) {
    Log 'dashboard reload in progress; waiting'
    Start-Sleep -Seconds 15
    continue
  }
  Log "dashboard unhealthy or down pid=$pidNow; starting start_local_dashboard.py --no-pull --no-sync-env"
  try {
    Start-Process -FilePath $Py -ArgumentList 'scripts\start_local_dashboard.py --no-pull --no-sync-env' -WorkingDirectory $Dir -WindowStyle Hidden | Out-Null
  } catch {
    Log "failed to start dashboard: $($_.Exception.Message)"
  }
  Start-Sleep -Seconds 25
}

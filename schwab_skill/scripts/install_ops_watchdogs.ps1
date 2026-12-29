# Registers the dashboard watchdog next to the existing scheduler task.
# Does not place orders. Run from an elevated or current-user PowerShell.

$ErrorActionPreference = 'Stop'
$Dir = 'D:\TradingBot\schwab_skill'
$Dash = Join-Path $Dir 'scripts\run_dashboard_forever.ps1'
$TaskName = 'TradingBot Dashboard'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Dash`"" -WorkingDirectory $Dir
$logon = New-ScheduledTaskTrigger -AtLogOn
$watch = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Days 3650)
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($logon, $watch) -Force | Out-Null
Write-Output "Registered $TaskName (logon + every 5 minutes)."

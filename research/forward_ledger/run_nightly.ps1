# Research-only nightly forward ledger. Does not touch the production scheduler.
$ErrorActionPreference = 'Continue'
$py = 'C:\Users\Sam Thoresen\AppData\Local\Programs\Python\Python312\python.exe'
$script = 'C:\TB_data\branches\forward_ledger\research\forward_ledger\run_nightly.py'
$logDir = 'C:\TB_data\forward_ledger\logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$log = Join-Path $logDir "nightly_$stamp.log"
& $py $script *> $log
exit $LASTEXITCODE

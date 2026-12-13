$local = Join-Path $HOME "admuter-data\recordings"
New-Item -ItemType Directory -Force $local | Out-Null

$onPi = ssh $env:ADMUTER_PI "ls admuter-data/recordings"
$missing = $onPi | Where-Object { -not (Test-Path (Join-Path $local $_)) }
if (-not $missing) {
    Write-Output "Nothing new on the Pi."
    exit
}

Write-Output "Copying $($missing.Count) new files:"
$missing | ForEach-Object { Write-Output "  $_" }
scp -r ($missing | ForEach-Object { "${env:ADMUTER_PI}:admuter-data/recordings/$_" }) $local

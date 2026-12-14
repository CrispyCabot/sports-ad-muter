$local = Join-Path $HOME "admuter-data"
$recordings = Join-Path $local "recordings"
New-Item -ItemType Directory -Force $recordings | Out-Null

$onPi = ssh $env:ADMUTER_PI "ls admuter-data/recordings"
$missing = $onPi | Where-Object { -not (Test-Path (Join-Path $recordings $_)) }
if ($missing) {
    Write-Output "Copying $($missing.Count) new files:"
    $missing | ForEach-Object { Write-Output "  $_" }
    scp -r ($missing | ForEach-Object { "${env:ADMUTER_PI}:admuter-data/recordings/$_" }) $recordings
} else {
    Write-Output "No new recordings on the Pi."
}
scp -q -r "${env:ADMUTER_PI}:admuter-data/scorebugs" "${env:ADMUTER_PI}:admuter-data/examples" $local

& (Join-Path $PSScriptRoot "backup-data.ps1")

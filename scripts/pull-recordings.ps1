$bucket = "sports-ad-muter-recordings"
$local = Join-Path $HOME "admuter-data"
$recordings = Join-Path $local "recordings"
New-Item -ItemType Directory -Force $recordings | Out-Null

$labelKeys = aws s3api list-objects-v2 --bucket $bucket --prefix incoming/ --query "Contents[?ends_with(Key, '.labels.csv')].Key" --output text
if ($LASTEXITCODE -ne 0) {
    Write-Output "Couldn't read the uploads. Sign in with 'aws login', then run this again."
    exit 1
}
$uploaded = @($labelKeys -split "\s+" | Where-Object { $_ -and $_ -ne "None" } | ForEach-Object { ($_ -replace '^incoming/', '') -replace '\.labels\.csv$', '' })
$new = @($uploaded | Where-Object { -not (Test-Path (Join-Path $recordings "$_.mkv")) })
foreach ($name in $new) {
    Write-Output "Downloading $name"
    aws s3 cp "s3://$bucket/incoming/$name.mkv" $recordings --only-show-errors
    aws s3 cp "s3://$bucket/incoming/$name.labels.csv" $recordings --only-show-errors
}
aws s3 sync "s3://$bucket/incoming/scorebugs" (Join-Path $local "scorebugs") --only-show-errors

& (Join-Path $PSScriptRoot "backup-data.ps1")
if ($LASTEXITCODE -ne 0) { exit 1 }
foreach ($name in $uploaded) {
    aws s3 rm "s3://$bucket/incoming/$name.mkv" --only-show-errors
    aws s3 rm "s3://$bucket/incoming/$name.labels.csv" --only-show-errors
}

Write-Output ""
if ($new) { Write-Output "New recordings: $($new -join ', ')" } else { Write-Output "No new recordings." }
$unverified = Get-ChildItem $recordings -Filter *.mkv |
    Where-Object { -not (Select-String -Path (Join-Path $recordings "$($_.BaseName).labels.csv") -Pattern ",verified" -Quiet) } |
    ForEach-Object { $_.BaseName }
if (-not $unverified) {
    Write-Output "Every recording's marks are verified."
    exit 0
}
Write-Output "Need verifying ($(@($unverified).Count)):"
$unverified | ForEach-Object { Write-Output "  $_" }
Write-Output "Opening the label editor. Press Ctrl+C here when you're done."
if (-not $env:VIRTUAL_ENV) { & (Join-Path $PSScriptRoot "..\.venv\Scripts\Activate.ps1") }
admuter labels

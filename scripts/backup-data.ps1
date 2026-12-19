$ErrorActionPreference = "Stop"
$local = Join-Path $HOME "admuter-data"
$repo = Join-Path (Split-Path $PSScriptRoot) "data"

robocopy (Join-Path $local "recordings") (Join-Path $repo "labels") *.labels.csv *.labels.orig.csv *.corners.json /NJH /NJS /NDL /NP
robocopy (Join-Path $local "scorebugs") (Join-Path $repo "scorebugs") /MIR /NJH /NJS /NDL /NP

Get-Content (Join-Path $repo "deleted-recordings.txt") | ForEach-Object {
    aws s3 rm s3://sports-ad-muter-recordings/recordings/ --recursive --exclude "*" --include "$_.*" --only-show-errors
}
aws s3 sync $local s3://sports-ad-muter-recordings --exclude "*" --include "recordings/*.mkv" --include "recordings/*.labels*.csv" --include "recordings/*.corners.json" --include "scorebugs/*" --include "examples/*"
if ($LASTEXITCODE -ne 0) {
    Write-Output "The recordings are NOT backed up. Sign in with 'aws login', then run scripts\backup-data.ps1 again."
    exit 1
}
Write-Output "Backed up to S3. Commit the data folder to keep the ad break marks and score bugs in the repo too."

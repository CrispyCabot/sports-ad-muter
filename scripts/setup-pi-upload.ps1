$user = "sports-ad-muter-pi"
$bucket = "sports-ad-muter-recordings"

aws iam get-user --user-name $user 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    aws iam create-user --user-name $user --tags Key=project,Value=sports-ad-muter | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Output "Couldn't create the upload user. Sign in with 'aws login' and run this again."; exit 1 }
}
aws iam put-user-policy --user-name $user --policy-name upload-recordings --policy-document "file://$PSScriptRoot\..\deploy\pi-upload-policy.json"

$key = (aws iam create-access-key --user-name $user) -join "`n" | ConvertFrom-Json
if (-not $key) { Write-Output "Couldn't make a key. A user can have 2 keys: delete an old one with 'aws iam list-access-keys --user-name $user' and 'aws iam delete-access-key --user-name $user --access-key-id <id>'."; exit 1 }
$region = aws s3api get-bucket-location --bucket $bucket --query LocationConstraint --output text
if ($region -eq "None") { $region = "us-east-1" }

@{ access_key_id = $key.AccessKey.AccessKeyId; secret_access_key = $key.AccessKey.SecretAccessKey; region = $region } |
    ConvertTo-Json | ssh $env:ADMUTER_PI "umask 077 && cat > ~/admuter-data/upload-key.json && systemctl --user restart admuter"
Write-Output "The Pi can now upload recordings. It restarted and uploads any finished recordings it has."

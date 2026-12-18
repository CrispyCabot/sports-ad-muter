$user = "sports-ad-muter-pi"
$bucket = "sports-ad-muter-recordings"

$key = (aws iam create-access-key --user-name $user) -join "`n" | ConvertFrom-Json
if (-not $key) {
    Write-Output "Couldn't make a key. Sign in with 'aws login' and check that the SportsAdMuter stack is deployed (infrastructure\README.md)."
    Write-Output "The user can have 2 keys: list them with 'aws iam list-access-keys --user-name $user' and delete an old one with 'aws iam delete-access-key --user-name $user --access-key-id <id>'."
    exit 1
}
$region = aws s3api get-bucket-location --bucket $bucket --query LocationConstraint --output text
if ($region -eq "None") { $region = "us-east-1" }

@{ access_key_id = $key.AccessKey.AccessKeyId; secret_access_key = $key.AccessKey.SecretAccessKey; region = $region } |
    ConvertTo-Json | ssh $env:ADMUTER_PI "umask 077 && cat > ~/admuter-data/upload-key.json && systemctl --user restart admuter"
Write-Output "The Pi can now upload recordings. It restarted and uploads any finished recordings it has."

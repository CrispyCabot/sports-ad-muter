# Infrastructure

The ad muter's AWS resources, as two CDK stacks in the personal AWS account, both tagged `project: sports-ad-muter` and `environment: prd`.

| Stack | Deployed by | Contains |
|---|---|---|
| `SportsAdMuter` | GitHub Actions on a push to `main` that changes `infrastructure/` | the S3 bucket `sports-ad-muter-recordings` and the IAM user `sports-ad-muter-pi` that the Pi uploads with |
| `SportsAdMuterBootstrap` | by hand, once | the role `SportsAdMuterGithubDeploy` that lets GitHub Actions deploy `SportsAdMuter`, only from `main` |

The bucket is private, keeps replaced and deleted files for 30 days, and stays if the stack is deleted. The Pi's user can only add files under `incoming/`. Its key is made by `scripts/setup-pi-upload.ps1`, never by the stack, so no key is kept in CloudFormation.

## One-time setup

In PowerShell, signed in to AWS as yourself:

```
cd $HOME\code\owned-apps\sports-ad-muter\sports-ad-muter\infrastructure
aws login
npm ci
npx cdk deploy --all
```

Then, in the same PowerShell window, give the repo its deploy role with the infrastructure repo's setup script, which runs in Git's bash:

```
cd <your chrisbridewell-infrastructure folder>
$arn = aws cloudformation describe-stacks --stack-name SportsAdMuterBootstrap --query "Stacks[0].Outputs[?OutputKey=='DeployRoleArn'].OutputValue" --output text
& "C:\Program Files\Git\bin\bash.exe" scripts/setup-app-repo.sh CrispyCabot/sports-ad-muter --aws-region us-east-1 --aws-deploy-role-arn $arn
```

## Working on it

```
npm run typecheck
npx cdk synth --quiet     # no AWS access needed
npx cdk diff              # compare with what is deployed
```

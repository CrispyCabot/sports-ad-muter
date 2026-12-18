import { App, Tags } from 'aws-cdk-lib';
import { BootstrapStack } from '../lib/bootstrap-stack.js';
import { SportsAdMuterStack } from '../lib/sports-ad-muter-stack.js';

const app = new App();
const env = {
  ...(process.env.CDK_DEFAULT_ACCOUNT ? { account: process.env.CDK_DEFAULT_ACCOUNT } : {}),
  region: process.env.CDK_DEFAULT_REGION ?? 'us-east-1',
};

const bootstrap = new BootstrapStack(app, 'SportsAdMuterBootstrap', {
  stackName: 'SportsAdMuterBootstrap',
  env,
  githubOwner: 'CrispyCabot',
  githubRepo: 'sports-ad-muter',
  githubOwnerId: '18431358',
  githubRepoId: '1492100458',
});

const sportsAdMuter = new SportsAdMuterStack(app, 'SportsAdMuter', { stackName: 'SportsAdMuter', env });

for (const stack of [bootstrap, sportsAdMuter]) {
  Tags.of(stack).add('environment', 'prd');
  Tags.of(stack).add('project', 'sports-ad-muter');
}

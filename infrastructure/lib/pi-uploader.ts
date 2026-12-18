import * as iam from 'aws-cdk-lib/aws-iam';
import type * as s3 from 'aws-cdk-lib/aws-s3';
import { Construct } from 'constructs';

/** The IAM user whose key the Pi uploads finished recordings with. It can only add files under incoming/. */
export class PiUploaderConstruct extends Construct {
  readonly user: iam.User;

  constructor(scope: Construct, id: string, recordings: s3.Bucket) {
    super(scope, id);

    this.user = new iam.User(this, 'User', { userName: 'sports-ad-muter-pi' });
    this.user.addToPolicy(
      new iam.PolicyStatement({
        actions: ['s3:PutObject', 's3:AbortMultipartUpload'],
        resources: [recordings.arnForObjects('incoming/*')],
      }),
    );
  }
}

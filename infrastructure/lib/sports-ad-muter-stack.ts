import { CfnOutput, Stack, type StackProps } from 'aws-cdk-lib';
import { Construct } from 'constructs';
import { PiUploaderConstruct } from './pi-uploader.js';
import { RecordingsBucketConstruct } from './recordings-bucket.js';

/** Everything the ad muter keeps in AWS. It runs on a Raspberry Pi and has no API or website. */
export class SportsAdMuterStack extends Stack {
  constructor(scope: Construct, id: string, props: StackProps) {
    super(scope, id, props);

    const recordings = new RecordingsBucketConstruct(this, 'Recordings');
    const piUploader = new PiUploaderConstruct(this, 'PiUploader', recordings.bucket);

    new CfnOutput(this, 'RecordingsBucketName', { value: recordings.bucket.bucketName });
    new CfnOutput(this, 'PiUploaderUserName', { value: piUploader.user.userName });
  }
}

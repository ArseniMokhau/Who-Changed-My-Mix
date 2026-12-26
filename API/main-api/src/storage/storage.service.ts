import {
  CreateBucketCommand,
  GetObjectCommand,
  HeadBucketCommand,
  NoSuchKey,
  PutObjectCommand,
  S3Client,
} from '@aws-sdk/client-s3';
import { Inject, Injectable } from '@nestjs/common';
import { createHash } from 'crypto';
import type { Readable } from 'stream';
import { storageKey, storageUri } from './storage-address';
import type { StoredKind } from './storage-address';
import { STORAGE_CONFIG } from './storage.config';
import type { StorageConfig } from './storage.config';

/** Off-chain storage in any S3-compatible server. Every method throws if it cannot be reached. */
@Injectable()
export class StorageService {
  private readonly s3: S3Client;
  private bucketReady?: Promise<void>;

  constructor(@Inject(STORAGE_CONFIG) private readonly config: StorageConfig) {
    this.s3 = new S3Client({
      endpoint: config.endpoint,
      region: config.region,
      forcePathStyle: true, // bucket in the path, not in the host name
      credentials: {
        accessKeyId: config.accessKey,
        secretAccessKey: config.secretKey,
      },
      maxAttempts: 2,
      requestHandler: {
        connectionTimeout: config.timeoutMs,
        socketTimeout: config.timeoutMs,
      },
      requestChecksumCalculation: 'WHEN_REQUIRED', // not every S3 server knows the newer checksums
      responseChecksumValidation: 'WHEN_REQUIRED',
    });
  }

  uri(kind: StoredKind, hash: string): string {
    return storageUri(this.config.bucket, kind, hash);
  }

  async put(kind: StoredKind, hash: string, data: Buffer): Promise<void> {
    await this.ensureBucket();
    await this.s3.send(
      new PutObjectCommand({
        Bucket: this.config.bucket,
        Key: storageKey(kind, hash),
        Body: data,
      }),
    );
  }

  /** Returns null when the object is not there. */
  async read(kind: StoredKind, hash: string): Promise<Buffer | null> {
    const stream = await this.open(kind, hash);
    return stream && Buffer.concat(await stream.toArray());
  }

  /** The SHA-256 of what is stored under this name now, or null when it is not there. */
  async currentHash(kind: StoredKind, hash: string): Promise<string | null> {
    const stream = await this.open(kind, hash);
    if (!stream) {
      return null;
    }
    const sha256 = createHash('sha256');
    for await (const chunk of stream) {
      sha256.update(chunk as Buffer);
    }
    return '0x' + sha256.digest('hex');
  }

  private async open(kind: StoredKind, hash: string): Promise<Readable | null> {
    await this.ensureBucket();
    try {
      const object = await this.s3.send(
        new GetObjectCommand({
          Bucket: this.config.bucket,
          Key: storageKey(kind, hash),
        }),
      );
      return object.Body as Readable;
    } catch (error) {
      if (error instanceof NoSuchKey) {
        return null;
      }
      throw error;
    }
  }

  private ensureBucket(): Promise<void> {
    this.bucketReady ??= this.createBucket().catch((error: unknown) => {
      this.bucketReady = undefined; // try again next time
      throw error;
    });
    return this.bucketReady;
  }

  private async createBucket(): Promise<void> {
    const bucket = { Bucket: this.config.bucket };
    try {
      await this.s3.send(new HeadBucketCommand(bucket));
    } catch (error) {
      if ((error as Error).name !== 'NotFound') {
        throw error;
      }
      await this.s3.send(new CreateBucketCommand(bucket));
    }
  }
}

import { Column, Entity, Index } from 'typeorm';
import { ChainEntry } from '../blockchain/chain-entry.entity';

export const ARTIFACT_TYPES = ['stem', 'mix', 'master', 'draft'] as const;
export type ArtifactType = (typeof ARTIFACT_TYPES)[number];

/** `initial` has no parents. `metadata` means the sound is the same and only the tags changed. */
export const CHANGE_TYPES = [
  'initial',
  'edit',
  'mix',
  'master',
  'metadata',
  'other',
] as const;
export type ChangeType = (typeof CHANGE_TYPES)[number];

/**
 * One version of a track. The chain has its file hash, parents, metadata hash and author;
 * this table is the fast index. A version without a signature is only a proposal and is
 * never sent to the chain.
 */
@Entity('versions')
export class Version extends ChainEntry {
  @Index()
  @Column({ type: 'uuid' })
  trackId: string;

  @Column({ type: 'varchar', length: 16 })
  artifactType: ArtifactType;

  @Column({ type: 'varchar', length: 16 })
  changeType: ChangeType;

  @Column({ type: 'varchar', nullable: true })
  description: string | null;

  /** Where the file comes from, for example the program that exported it. */
  @Column({ type: 'varchar', nullable: true })
  source: string | null;

  @Column()
  authorName: string;

  @Column({ type: 'varchar', length: 42 })
  authorAddress: string;

  @Column()
  originalFileName: string;

  /** SHA-256 of the file bytes. Several people may propose a file, but only one can sign it first. */
  @Index({ unique: true, where: 'signature IS NOT NULL' })
  @Column({ type: 'varchar', length: 66 })
  fileHash: string;

  /** SHA-256 of the standard WAV copy. The same for two files that only differ in their tags. */
  @Index()
  @Column({ type: 'varchar', length: 66 })
  audioHash: string;

  /** SHA-256 of the metadata JSON in the off-chain storage. */
  @Column({ type: 'varchar', length: 66 })
  metadataHash: string;

  /** File hashes of the parents, in the order that was signed. */
  @Column({ type: 'varchar', array: true })
  parentHashes: string[];

  @Column({ type: 'float' })
  durationSec: number;

  @Column({ type: 'varchar', nullable: true })
  signature: string | null;

  @Column({ type: 'timestamptz', nullable: true })
  signedAt: Date | null;
}

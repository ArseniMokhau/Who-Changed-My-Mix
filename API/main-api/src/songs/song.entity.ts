import {
  Column,
  CreateDateColumn,
  Entity,
  Index,
  PrimaryGeneratedColumn,
} from 'typeorm';

export enum SongStatus {
  /** Saved in the database, waiting for the next batch. */
  Pending = 'PENDING',
  /** Sent to the chain in a transaction, waiting for confirmations. */
  Submitted = 'SUBMITTED',
  /** On the chain with enough confirmations. */
  Confirmed = 'CONFIRMED',
  /** Gave up after the maximum number of attempts. */
  Failed = 'FAILED',
}

/** A registered original. The chain is the source of truth; this table is the fast index of it. */
@Entity('songs')
export class Song {
  @PrimaryGeneratedColumn('uuid')
  id: string;

  @Column()
  title: string;

  @Column({ type: 'varchar', nullable: true })
  artist: string | null;

  @Column()
  originalFileName: string;

  @Index({ unique: true })
  @Column({ type: 'varchar', length: 66 })
  fileHash: string;

  @Index()
  @Column({ type: 'varchar', length: 16, default: SongStatus.Pending })
  status: SongStatus;

  @Column({ type: 'int', default: 0 })
  attempts: number;

  @Column({ type: 'varchar', length: 66, nullable: true })
  txHash: string | null;

  @Column({ type: 'timestamptz', nullable: true })
  submittedAt: Date | null;

  /** Block that mined the registration, set as soon as it is mined (before it is confirmed). */
  @Column({ type: 'int', nullable: true })
  blockNumber: number | null;

  /** Block timestamp at which the chain registered the hash. */
  @Column({ type: 'timestamptz', nullable: true })
  registeredAt: Date | null;

  /** Account that registered the hash, as recorded by the contract. */
  @Column({ type: 'varchar', length: 42, nullable: true })
  registrant: string | null;

  @Column({ type: 'varchar', nullable: true })
  lastError: string | null;

  @CreateDateColumn({ type: 'timestamptz' })
  createdAt: Date;
}

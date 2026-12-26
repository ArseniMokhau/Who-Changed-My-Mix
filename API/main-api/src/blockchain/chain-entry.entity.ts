import {
  Column,
  CreateDateColumn,
  Index,
  PrimaryGeneratedColumn,
} from 'typeorm';

export enum RegistrationStatus {
  /** Saved in the database, waiting for the next batch. */
  Pending = 'PENDING',
  /** Sent to the chain in a transaction, waiting for confirmations. */
  Submitted = 'SUBMITTED',
  /** On the chain with enough confirmations. */
  Confirmed = 'CONFIRMED',
  /** Gave up after the maximum number of attempts. */
  Failed = 'FAILED',
}

/** What every row that goes to the chain has in common. */
export abstract class ChainEntry {
  @PrimaryGeneratedColumn('uuid')
  id: string;

  @Index()
  @Column({ type: 'varchar', length: 16, default: RegistrationStatus.Pending })
  status: RegistrationStatus;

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

  @Column({ type: 'varchar', nullable: true })
  lastError: string | null;

  @CreateDateColumn({ type: 'timestamptz' })
  createdAt: Date;
}

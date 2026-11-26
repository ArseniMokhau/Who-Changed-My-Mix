import { Entity, Column, PrimaryGeneratedColumn, CreateDateColumn } from 'typeorm';
import type { BlockchainMatch } from '../songs/registration-rules';

@Entity('audio_metadata')
export class AudioMetadata {
  @PrimaryGeneratedColumn('uuid')
  id: string;

  @Column()
  originalFileName: string;

  @Column()
  storagePath: string; 

  @Column({ default: 'PENDING' })
  status: string;

  @Column({ nullable: true })
  blockchainHash: string;

  /** REGISTERED, PENDING, NOT_REGISTERED, CHAIN_MISMATCH or CHAIN_UNAVAILABLE at upload time. */
  @Column({ type: 'varchar', nullable: true })
  blockchainMatch: BlockchainMatch | null;

  @Column({ type: 'uuid', nullable: true })
  matchedSongId: string | null;

  // With time zone: a plain timestamp is read back as local time and shifts by the UTC offset.
  @CreateDateColumn({ type: 'timestamptz' })
  createdAt: Date;

  @Column({ type: 'float', nullable: true })
  manipulationScore: number | null;

  @Column({ type: 'boolean', nullable: true })
  isManipulated: boolean | null;

  /** Why the AI analysis failed, when status is 'failed'. */
  @Column({ type: 'varchar', nullable: true })
  aiError: string | null;
}
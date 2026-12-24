import {
  Column,
  CreateDateColumn,
  Entity,
  Index,
  PrimaryColumn,
  UpdateDateColumn,
} from 'typeorm';
import type { ComparisonReport, ReportText } from './comparison-result';

export type ComparisonStatus = 'PENDING' | 'COMPLETED' | 'FAILED';

/** FIXED: only our own sentences. WRITING: the language model is asked. CHECKED: its sentences passed the check. */
export type TextStatus = 'FIXED' | 'WRITING' | 'CHECKED';

/** What was changed between a registered version and another version or an uploaded file. */
@Entity('comparisons')
@Index(['originalAudioHash', 'suspectAudioHash'])
export class Comparison {
  /** Set by the service, because the files for the worker are named after it. */
  @PrimaryColumn('uuid')
  id: string;

  @Column({ type: 'uuid' })
  originalId: string;

  /** Null when the suspect is an uploaded file that is not registered. */
  @Column({ type: 'uuid', nullable: true })
  suspectId: string | null;

  @Column()
  suspectFileName: string;

  @Column({ type: 'double precision' })
  suspectDurationSec: number;

  /** The same two sounds always give the same report, so it is only made once. */
  @Column({ type: 'varchar', length: 66 })
  originalAudioHash: string;

  @Column({ type: 'varchar', length: 66 })
  suspectAudioHash: string;

  @Column({ type: 'varchar', length: 16, default: 'PENDING' })
  status: ComparisonStatus;

  @Column({ type: 'varchar', nullable: true })
  error: string | null;

  @Column({ type: 'jsonb', nullable: true })
  report: ComparisonReport | null;

  @Column({ type: 'jsonb', nullable: true })
  text: ReportText | null;

  @Column({ type: 'varchar', length: 16, default: 'FIXED' })
  textStatus: TextStatus;

  @CreateDateColumn({ type: 'timestamptz' })
  createdAt: Date;

  @UpdateDateColumn({ type: 'timestamptz' })
  updatedAt: Date;
}

import {
  Column,
  CreateDateColumn,
  Entity,
  PrimaryGeneratedColumn,
} from 'typeorm';

/** A piece of music. Its stems, drafts, mixes and masters are versions. */
@Entity('tracks')
export class Track {
  @PrimaryGeneratedColumn('uuid')
  id: string;

  @Column()
  title: string;

  @Column({ type: 'varchar', nullable: true })
  artist: string | null;

  @CreateDateColumn({ type: 'timestamptz' })
  createdAt: Date;
}

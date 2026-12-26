import { Column, Entity, Index } from 'typeorm';
import { ChainEntry } from '../blockchain/chain-entry.entity';

export { RegistrationStatus as SongStatus } from '../blockchain/chain-entry.entity';

/** A registered original. The chain is the source of truth; this table is the fast index of it. */
@Entity('songs')
export class Song extends ChainEntry {
  @Column()
  title: string;

  @Column({ type: 'varchar', nullable: true })
  artist: string | null;

  @Column()
  originalFileName: string;

  @Index({ unique: true })
  @Column({ type: 'varchar', length: 66 })
  fileHash: string;

  /** Account that registered the hash, as recorded by the contract. */
  @Column({ type: 'varchar', length: 42, nullable: true })
  registrant: string | null;
}

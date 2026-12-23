import { Injectable, NotFoundException } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { Track } from './track.entity';
import type { NewTrack } from './version-rules';

@Injectable()
export class TracksService {
  constructor(
    @InjectRepository(Track) private readonly tracks: Repository<Track>,
  ) {}

  create(input: NewTrack): Promise<Track> {
    return this.tracks.save(this.tracks.create(input));
  }

  list(limit: number): Promise<Track[]> {
    return this.tracks.find({ order: { createdAt: 'DESC' }, take: limit });
  }

  async get(id: string): Promise<Track> {
    const track = await this.tracks.findOne({ where: { id } });
    if (!track) {
      throw new NotFoundException(`Track ${id} not found.`);
    }
    return track;
  }
}

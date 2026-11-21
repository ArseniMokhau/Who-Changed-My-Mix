import { Injectable, NotFoundException } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { InjectQueue } from '@nestjs/bull';
import type { Queue } from 'bull';
import { AudioMetadata } from './audio.entity';
import { toAiResultUpdate } from './ai-result';
import type { AiResultBody } from './ai-result';
import { sha256Hex } from '../blockchain/file-hash';
import { SongsService } from '../songs/songs.service';
import * as fs from 'fs';
import * as path from 'path';

@Injectable()
export class AudioService {
  constructor(
    @InjectRepository(AudioMetadata)
    private audioRepository: Repository<AudioMetadata>,
    @InjectQueue('audio-analysis')
    private audioQueue: Queue,
    private readonly songsService: SongsService,
  ) {}

  async processNewFile(file: Express.Multer.File): Promise<AudioMetadata> {

    const uploadDir = path.join(process.cwd(), 'storage', 'uploads');

    if (!fs.existsSync(uploadDir)) {
      fs.mkdirSync(uploadDir, { recursive: true });
    }

    const fileName = `${Date.now()}-${file.originalname}`;
    const storagePath = path.join(uploadDir, fileName);

    fs.writeFileSync(storagePath, file.buffer);

    const fileHash = sha256Hex(file.buffer);
    const { match, song } = await this.songsService.findMatch(fileHash);

    const metadata = this.audioRepository.create({
      originalFileName: file.originalname,
      storagePath: storagePath,
      blockchainHash: fileHash,
      blockchainMatch: match,
      matchedSongId: song?.id ?? null,
    });
    const savedMetadata = await this.audioRepository.save(metadata);

    await this.audioQueue.add('analyze-mix', {
      metadataId: savedMetadata.id,
      filePath: storagePath,
    });

    return savedMetadata;
  }

  async saveAiResult(body: AiResultBody) {
    const record = await this.audioRepository.findOne({ where: { id: body.metadataId } });

    if (record) {
      Object.assign(record, toAiResultUpdate(body));
      await this.audioRepository.save(record);
      console.log(`Updated database for file ID: ${body.metadataId} (AI ${record.status})`);
    }
  }

  async getAudioStastus(metadataId: string): Promise<AudioMetadata> {
    const record = await this.audioRepository.findOne({where: {id: metadataId}})

    if (!record) {
      throw new Error('Audio record not found');
    }

    return record;
  }
}
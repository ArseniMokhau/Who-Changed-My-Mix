import { Injectable, NotFoundException } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { Repository } from 'typeorm';
import { InjectQueue } from '@nestjs/bull';
import type { Queue } from 'bull';
import { AudioMetadata } from './audio.entity';
import { toAiResultUpdate } from './ai-result';
import type { AiResultBody } from './ai-result';
import { toVerificationResponse } from './verification.dto';
import type {
  VerificationListResponse,
  VerificationResponse,
} from './verification.dto';
import { sha256Hex } from '../blockchain/file-hash';
import { SongsService } from '../songs/songs.service';
import * as fs from 'fs';
import * as path from 'path';

export const AUDIO_QUEUE = 'audio-analysis';

@Injectable()
export class AudioService {
  constructor(
    @InjectRepository(AudioMetadata)
    private audioRepository: Repository<AudioMetadata>,
    @InjectQueue(AUDIO_QUEUE)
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

  /** The newest verifications, plus totals over all of them. */
  async listVerifications(limit: number): Promise<VerificationListResponse> {
    const [records, total, manipulated] = await Promise.all([
      this.audioRepository.find({ order: { createdAt: 'DESC' }, take: limit }),
      this.audioRepository.count(),
      this.audioRepository.count({ where: { isManipulated: true } }),
    ]);
    return { items: await this.toVerifications(records), total, manipulated };
  }

  async getVerification(id: string): Promise<VerificationResponse | null> {
    const record = await this.audioRepository.findOne({ where: { id } });
    return record ? (await this.toVerifications([record]))[0] : null;
  }

  async toVerifications(records: AudioMetadata[]): Promise<VerificationResponse[]> {
    const songIds = [
      ...new Set(records.map((r) => r.matchedSongId).filter((id): id is string => id !== null)),
    ];
    const songs = new Map((await this.songsService.findByIds(songIds)).map((s) => [s.id, s]));
    // The current block is only needed for the proof of registered files.
    const currentBlock = records.some((r) => r.blockchainMatch === 'REGISTERED')
      ? await this.songsService.currentBlock()
      : null;
    return records.map((r) =>
      toVerificationResponse(
        r,
        r.matchedSongId ? (songs.get(r.matchedSongId) ?? null) : null,
        currentBlock,
      ),
    );
  }

  async getAudioStastus(metadataId: string): Promise<AudioMetadata> {
    const record = await this.audioRepository.findOne({where: {id: metadataId}})

    if (!record) {
      throw new Error('Audio record not found');
    }

    return record;
  }
}
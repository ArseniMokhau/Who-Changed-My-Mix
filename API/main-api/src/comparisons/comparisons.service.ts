import {
  BadRequestException,
  Injectable,
  Logger,
  NotFoundException,
  ServiceUnavailableException,
} from '@nestjs/common';
import { InjectQueue } from '@nestjs/bull';
import { InjectRepository } from '@nestjs/typeorm';
import type { Queue } from 'bull';
import { randomUUID } from 'crypto';
import { mkdir, rm, writeFile } from 'fs/promises';
import * as path from 'path';
import { Repository } from 'typeorm';
import { StorageService } from '../storage/storage.service';
import { StandardCopyService } from '../versions/standard-copy.service';
import type { Version } from '../versions/version.entity';
import { VersionsService } from '../versions/versions.service';
import { toComparisonResponse } from './comparison.dto';
import type { ComparisonResponse } from './comparison.dto';
import { Comparison } from './comparison.entity';
import type { TextStatus } from './comparison.entity';
import type {
  ComparisonReport,
  ReportText,
  TextQuestion,
  WorkerResult,
} from './comparison-result';
import { canReuse, pairProblem } from './comparison-rules';
import type { NewComparison } from './comparison-rules';
import { LanguageModelService } from './language-model.service';

export const COMPARISON_QUEUE = 'comparison';

/** One side of a comparison: a registered version, or an uploaded file that is not kept. */
interface Suspect {
  version: Version | null;
  fileName: string;
  audioHash: string;
  durationSec: number;
  trackId?: string;
  wav: () => Promise<Buffer>;
}

@Injectable()
export class ComparisonsService {
  private readonly logger = new Logger(ComparisonsService.name);
  /** Shared with the worker, which reads the files by these paths. */
  private readonly folder = path.join(process.cwd(), 'storage', 'comparisons');

  constructor(
    @InjectRepository(Comparison)
    private readonly comparisons: Repository<Comparison>,
    @InjectQueue(COMPARISON_QUEUE) private readonly queue: Queue,
    private readonly versions: VersionsService,
    private readonly storage: StorageService,
    private readonly standardCopies: StandardCopyService,
    private readonly languageModel: LanguageModelService,
  ) {}

  /** Starts a comparison, or returns the one that was already made of the same two sounds. */
  async create(
    input: NewComparison,
    file?: Express.Multer.File,
  ): Promise<{ comparison: Comparison; isNew: boolean }> {
    const original = await this.versions.get(input.originalId);
    const suspect = await this.findSuspect(input.suspectId, file);
    const problem = pairProblem(original, suspect);
    if (problem) {
      throw new BadRequestException([problem]);
    }
    const known = await this.findReusable(original, suspect);
    if (known) {
      return { comparison: known, isNew: false };
    }

    const id = randomUUID();
    const [originalWav, suspectWav] = await Promise.all([
      this.readSound(original),
      suspect.wav(),
    ]);
    const { originalPath, suspectPath } = this.pathsOf(id);
    await mkdir(this.folder, { recursive: true });
    await writeFile(originalPath, originalWav);
    await writeFile(suspectPath, suspectWav);
    await this.comparisons.save(
      this.comparisons.create({
        id,
        originalId: original.id,
        suspectId: suspect.version?.id ?? null,
        suspectFileName: suspect.fileName,
        suspectDurationSec: suspect.durationSec,
        originalAudioHash: original.audioHash,
        suspectAudioHash: suspect.audioHash,
      }),
    );
    await this.queue.add({
      kind: 'compare',
      comparisonId: id,
      originalPath,
      suspectPath,
    });
    return { comparison: await this.get(id), isNew: true };
  }

  async get(id: string): Promise<Comparison> {
    const comparison = await this.comparisons.findOne({ where: { id } });
    if (!comparison) {
      throw new NotFoundException(`Comparison ${id} not found.`);
    }
    return comparison;
  }

  /** Newest first. */
  list(limit: number): Promise<Comparison[]> {
    return this.comparisons.find({ order: { createdAt: 'DESC' }, take: limit });
  }

  async describe(comparison: Comparison): Promise<ComparisonResponse> {
    const [original, suspect] = await Promise.all([
      this.versions.get(comparison.originalId),
      comparison.suspectId ? this.versions.get(comparison.suspectId) : null,
    ]);
    return toComparisonResponse(comparison, original, suspect);
  }

  /** Saves what the worker found. The report can be read at once; a nicer text may follow. */
  async saveResult(id: string, result: WorkerResult): Promise<void> {
    await this.get(id);
    const { originalPath, suspectPath } = this.pathsOf(id);
    await rm(originalPath, { force: true });
    await rm(suspectPath, { force: true });
    if (result.status === 'failed') {
      await this.comparisons.update(id, {
        status: 'FAILED',
        error: result.error,
      });
      return;
    }
    const question = this.languageModel.enabled ? result.question : null;
    const { report, text } = result;
    await this.comparisons.update(id, {
      status: 'COMPLETED',
      error: null,
      report,
      text,
      textStatus: question ? 'WRITING' : 'FIXED',
    });
    if (question) {
      void this.askForText(id, report, question);
    }
  }

  /** The answer goes back to the worker, which checks every sentence. Without an answer the fixed text stays. */
  async askForText(
    id: string,
    report: ComparisonReport,
    question: TextQuestion,
  ): Promise<void> {
    try {
      const answer = await this.languageModel.ask(question);
      await this.queue.add({ kind: 'text', comparisonId: id, report, answer });
    } catch (error) {
      this.logger.warn(
        `No text from the language model: ${(error as Error).message}`,
      );
      await this.comparisons.update(id, { textStatus: 'FIXED' });
    }
  }

  async saveText(id: string, text: ReportText): Promise<void> {
    await this.get(id);
    const byModel = text.sentences.some(
      (s) => s.written_by === 'language model',
    );
    const textStatus: TextStatus = byModel ? 'CHECKED' : 'FIXED';
    await this.comparisons.update(id, { text, textStatus });
  }

  private async findSuspect(
    id: string | null,
    file: Express.Multer.File | undefined,
  ): Promise<Suspect> {
    if (id !== null) {
      const version = await this.versions.get(id);
      return {
        version,
        fileName: version.originalFileName,
        audioHash: version.audioHash,
        durationSec: version.durationSec,
        trackId: version.trackId,
        wav: () => this.readSound(version),
      };
    }
    const { wav, copy } = await this.standardCopies.make(file!.buffer);
    return {
      version: null,
      fileName: file!.originalname,
      audioHash: copy.sha256,
      durationSec: copy.durationSec,
      wav: () => Promise.resolve(wav),
    };
  }

  private async findReusable(
    original: Version,
    suspect: Suspect,
  ): Promise<Comparison | null> {
    const [latest] = await this.comparisons.find({
      where: {
        originalId: original.id,
        originalAudioHash: original.audioHash,
        suspectAudioHash: suspect.audioHash,
      },
      order: { createdAt: 'DESC' },
      take: 1,
    });
    const sameSuspect =
      latest &&
      latest.suspectId === (suspect.version?.id ?? null) &&
      latest.suspectFileName === suspect.fileName;
    return sameSuspect && canReuse(latest, new Date()) ? latest : null;
  }

  private async readSound(version: Version): Promise<Buffer> {
    let wav: Buffer | null;
    try {
      wav = await this.storage.read('standard', version.audioHash);
    } catch (error) {
      throw new ServiceUnavailableException(
        `The file storage cannot be reached: ${(error as Error).message}`,
      );
    }
    if (!wav) {
      throw new NotFoundException(
        `The stored sound of version ${version.id} is missing.`,
      );
    }
    return wav;
  }

  private pathsOf(id: string) {
    return {
      originalPath: path.join(this.folder, `${id}-original.wav`),
      suspectPath: path.join(this.folder, `${id}-suspect.wav`),
    };
  }
}

import {
  BadRequestException,
  Injectable,
  ServiceUnavailableException,
} from '@nestjs/common';
import { execFile } from 'child_process';
import { mkdtemp, readFile, rm, writeFile } from 'fs/promises';
import { tmpdir } from 'os';
import * as path from 'path';
import { promisify } from 'util';
import { sha256Hex } from '../blockchain/file-hash';
import { wavInfo } from './wav-info';

const run = promisify(execFile);

// Only plain audio files. Playlists and similar formats could make ffmpeg read other files.
const INPUT_FORMATS = 'wav,w64,aiff,flac,mp3,ogg';

export interface StandardCopy {
  sha256: string;
  format: string;
  channels: number;
  durationSec: number;
  /** MP3 decoding and resampling can differ in the last bit between ffmpeg versions. */
  madeWith: string;
}

/**
 * Decodes every upload to the same format: WAV PCM, 44.1 kHz, 24 bit, without tags. Two files with
 * the same sound but other tags get the same copy. 24 bit, because 16 would hide small changes.
 */
@Injectable()
export class StandardCopyService {
  private readonly ffmpeg = process.env.FFMPEG_PATH || 'ffmpeg';
  private readonly timeoutMs = Number(process.env.FFMPEG_TIMEOUT_MS) || 60_000;
  private version?: string;

  async make(file: Buffer): Promise<{ wav: Buffer; copy: StandardCopy }> {
    const madeWith = await this.ffmpegVersion();
    const folder = await mkdtemp(path.join(tmpdir(), 'wcmm-'));
    try {
      const input = path.join(folder, 'input');
      const output = path.join(folder, 'standard.wav');
      await writeFile(input, file);
      try {
        // prettier-ignore
        await run(this.ffmpeg, [
          '-v', 'error', '-nostdin',
          '-protocol_whitelist', 'file', '-format_whitelist', INPUT_FORMATS, '-i', input,
          '-map', '0:a:0', '-map_metadata', '-1', '-ar', '44100', '-c:a', 'pcm_s24le',
          '-fflags', '+bitexact', '-flags:a', '+bitexact', output,
        ], { timeout: this.timeoutMs });
      } catch (error) {
        throw new BadRequestException([
          (error as { killed?: boolean }).killed
            ? `The file could not be decoded within ${this.timeoutMs} ms.`
            : 'The file cannot be read as audio. Use WAV, AIFF, FLAC, MP3 or OGG.',
        ]);
      }
      const wav = await readFile(output);
      const info = wavInfo(wav);
      const format = 'WAV PCM, 44100 Hz, 24 bit';
      return {
        wav,
        copy: { sha256: sha256Hex(wav), format, ...info, madeWith },
      };
    } finally {
      await rm(folder, { recursive: true, force: true });
    }
  }

  private async ffmpegVersion(): Promise<string> {
    if (this.version === undefined) {
      const { stdout } = await run(this.ffmpeg, ['-version'], {
        timeout: this.timeoutMs,
      }).catch(() => {
        throw new ServiceUnavailableException(
          'FFmpeg is needed to read audio files. Install it or set FFMPEG_PATH.',
        );
      });
      this.version = /^ffmpeg version \S+/.exec(stdout)?.[0] ?? 'ffmpeg';
    }
    return this.version;
  }
}

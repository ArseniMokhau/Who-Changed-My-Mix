import { execFileSync } from 'child_process';
import { mkdtempSync, readFileSync, rmSync } from 'fs';
import { tmpdir } from 'os';
import * as path from 'path';
import { sha256Hex } from '../blockchain/file-hash';
import { StandardCopyService } from './standard-copy.service';
import { wavInfo } from './wav-info';

// These tests need FFmpeg, like the service itself.
describe('StandardCopyService', () => {
  const service = new StandardCopyService();
  let folder: string;

  /** A generated tone, only for tests. */
  function tone(name: string, ...options: string[]): Buffer {
    const file = path.join(folder, name);
    const source = 'sine=frequency=440:sample_rate=44100:duration=1';
    // prettier-ignore
    execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', source, '-ac', '2', ...options, file]);
    return readFileSync(file);
  }

  beforeAll(() => {
    folder = mkdtempSync(path.join(tmpdir(), 'wcmm-test-'));
  });
  afterAll(() => rmSync(folder, { recursive: true, force: true }));

  it('gives files that only differ in their tags the same copy', async () => {
    const plain = tone('plain.mp3');
    const tagged = tone('tagged.mp3', '-metadata', 'title=New title');

    const [a, b] = await Promise.all([
      service.make(plain),
      service.make(tagged),
    ]);

    expect(sha256Hex(plain)).not.toBe(sha256Hex(tagged));
    expect(a.copy.sha256).toBe(b.copy.sha256);
  });

  it('notices a very small change of the sound', async () => {
    const [a, b] = await Promise.all([
      service.make(tone('a.flac', '-sample_fmt', 's32')),
      service.make(
        tone('b.flac', '-sample_fmt', 's32', '-af', 'volume=0.9999'),
      ),
    ]);

    expect(a.copy.sha256).not.toBe(b.copy.sha256);
  });

  it('writes 44.1 kHz WAV and reports channels, length and the ffmpeg version', async () => {
    const { wav, copy } = await service.make(tone('48k.wav', '-ar', '48000'));

    expect(wavInfo(wav)).toEqual({ channels: 2, durationSec: 1 });
    expect(copy).toMatchObject({ channels: 2, durationSec: 1 });
    expect(copy.sha256).toBe(sha256Hex(wav));
    expect(copy.madeWith).toMatch(/^ffmpeg version /);
  });

  it('refuses text and playlists with a 400', async () => {
    const playlist = Buffer.from('#EXTM3U\n#EXTINF:1,\nC:/secret.wav\n');

    await expect(service.make(Buffer.from('hello'))).rejects.toMatchObject({
      status: 400,
    });
    await expect(service.make(playlist)).rejects.toMatchObject({ status: 400 });
  });
});

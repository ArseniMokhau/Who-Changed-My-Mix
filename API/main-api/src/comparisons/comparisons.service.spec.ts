import type { Queue } from 'bull';
import { existsSync, readFileSync } from 'fs';
import { mkdtemp, rm } from 'fs/promises';
import { tmpdir } from 'os';
import * as path from 'path';
import type { Repository } from 'typeorm';
import type { StorageService } from '../storage/storage.service';
import type { StandardCopyService } from '../versions/standard-copy.service';
import type { Version } from '../versions/version.entity';
import type { VersionsService } from '../versions/versions.service';
import { Comparison } from './comparison.entity';
import type { ComparisonReport, WorkerResult } from './comparison-result';
import { ComparisonsService } from './comparisons.service';
import type { LanguageModelService } from './language-model.service';

const version = (id: string, audioHash: string, parentHashes: string[] = []) =>
  ({
    id,
    audioHash,
    trackId: 'track-1',
    fileHash: `file-${id}`,
    parentHashes,
    originalFileName: `${id}.wav`,
    authorName: 'Anna',
    changeType: 'mix',
    durationSec: 10,
  }) as Version;

const upload = {
  buffer: Buffer.from('mp3'),
  originalname: 'found.mp3',
} as Express.Multer.File;
const result: WorkerResult = {
  status: 'completed',
  report: { changes: [] } as unknown as ComparisonReport,
  text: { text: 'Fixed.', sentences: [] },
  question: { messages: [], schema: {} },
};

let folder: string;

beforeEach(async () => {
  folder = await mkdtemp(path.join(tmpdir(), 'wcmm-test-'));
  jest.spyOn(process, 'cwd').mockReturnValue(folder);
});

afterEach(async () => {
  jest.restoreAllMocks();
  await rm(folder, { recursive: true, force: true });
});

function setup(options: { enabled?: boolean } = {}) {
  const rows: Comparison[] = [];
  const versions = [version('v1', '0x1'), version('v2', '0x2', ['file-v1'])];
  const repository = {
    create: (c: Partial<Comparison>) =>
      Object.assign(new Comparison(), {
        status: 'PENDING',
        textStatus: 'FIXED',
        createdAt: new Date(),
        updatedAt: new Date(),
        ...c,
      }),
    save: (c: Comparison) => Promise.resolve(rows.push(c)),
    findOne: ({ where }: { where: { id: string } }) =>
      Promise.resolve(rows.find((c) => c.id === where.id) ?? null),
    find: ({ where }: { where: Partial<Comparison> }) =>
      Promise.resolve(
        rows.filter(
          (c) =>
            c.originalId === where.originalId &&
            c.suspectAudioHash === where.suspectAudioHash,
        ),
      ),
    update: (id: string, changes: Partial<Comparison>) =>
      Promise.resolve(Object.assign(rows.find((c) => c.id === id)!, changes)),
  };
  const queue = {
    add: jest.fn((job: Record<string, unknown>) => Promise.resolve(job)),
  };
  const storage = {
    read: jest.fn(
      (_: string, hash: string): Promise<Buffer | null> =>
        Promise.resolve(Buffer.from(`sound ${hash}`)),
    ),
  };
  const languageModel = {
    enabled: options.enabled ?? true,
    ask: jest.fn(() => Promise.resolve('{"C1": "Louder."}')),
  };
  const service = new ComparisonsService(
    repository as unknown as Repository<Comparison>,
    queue as unknown as Queue,
    {
      get: (id: string) => Promise.resolve(versions.find((v) => v.id === id)!),
    } as unknown as VersionsService,
    storage as unknown as StorageService,
    {
      make: () =>
        Promise.resolve({
          wav: Buffer.from('wav'),
          copy: { sha256: '0x3', durationSec: 7 },
        }),
    } as unknown as StandardCopyService,
    languageModel as unknown as LanguageModelService,
  );
  return { service, rows, queue, storage, languageModel };
}

describe('ComparisonsService.create', () => {
  it('hands both sounds to the worker', async () => {
    const { service, queue } = setup();

    const { comparison, isNew } = await service.create({
      originalId: 'v1',
      suspectId: 'v2',
    });

    expect(isNew).toBe(true);
    const job = queue.add.mock.calls[0][0];
    expect(job).toMatchObject({ kind: 'compare', comparisonId: comparison.id });
    expect(readFileSync(job.originalPath as string, 'utf8')).toBe('sound 0x1');
    expect(readFileSync(job.suspectPath as string, 'utf8')).toBe('sound 0x2');
    expect(await service.describe(comparison)).toMatchObject({
      status: 'PENDING',
      isDirectChild: true,
      suspect: { versionId: 'v2', changeType: 'mix' },
    });
  });

  it('compares with a file that is not registered', async () => {
    const { service, queue } = setup();

    const { comparison } = await service.create(
      { originalId: 'v1', suspectId: null },
      upload,
    );

    const job = queue.add.mock.calls[0][0];
    expect(readFileSync(job.suspectPath as string, 'utf8')).toBe('wav');
    expect((await service.describe(comparison)).suspect).toMatchObject({
      versionId: null,
      fileName: 'found.mp3',
      durationSec: 7,
    });
  });

  it('measures the same two sounds only once', async () => {
    const { service, queue } = setup();
    const pair = { originalId: 'v1', suspectId: 'v2' };
    const first = await service.create(pair);

    const second = await service.create(pair);
    await service.saveResult(first.comparison.id, {
      status: 'failed',
      error: 'broken',
    });
    const third = await service.create(pair);

    expect(second.isNew).toBe(false);
    expect(second.comparison.id).toBe(first.comparison.id);
    expect(third.isNew).toBe(true);
    expect(queue.add).toHaveBeenCalledTimes(2);
  });

  it('refuses the same sound and a missing file', async () => {
    const { service, storage, rows } = setup();
    await expect(
      service.create({ originalId: 'v1', suspectId: 'v1' }),
    ).rejects.toMatchObject({ status: 400 });
    storage.read.mockResolvedValue(null);
    await expect(
      service.create({ originalId: 'v1', suspectId: 'v2' }),
    ).rejects.toMatchObject({ status: 404 });
    storage.read.mockRejectedValue(new Error('ECONNREFUSED'));
    await expect(
      service.create({ originalId: 'v1', suspectId: 'v2' }),
    ).rejects.toMatchObject({ status: 503 });
    expect(rows).toHaveLength(0);
  });
});

describe('ComparisonsService results', () => {
  const pair = { originalId: 'v1', suspectId: 'v2' };
  const settled = () => new Promise((resolve) => setImmediate(resolve));

  it('shows the report at once and sends the answer of the language model to the check', async () => {
    const { service, queue, rows } = setup();
    const { comparison } = await service.create(pair);
    const { originalPath } = queue.add.mock.calls[0][0];

    await service.saveResult(comparison.id, result);

    expect(rows[0]).toMatchObject({
      status: 'COMPLETED',
      textStatus: 'WRITING',
      text: { text: 'Fixed.' },
    });
    expect(existsSync(originalPath as string)).toBe(false);
    await settled();
    expect(queue.add).toHaveBeenLastCalledWith(
      expect.objectContaining({ kind: 'text', answer: '{"C1": "Louder."}' }),
    );
    await service.saveText(comparison.id, {
      text: 'Louder.',
      sentences: [
        {
          text: 'Louder.',
          source: 'changes[0]',
          confidence: 1,
          written_by: 'language model',
        },
      ],
    });
    expect(rows[0]).toMatchObject({
      textStatus: 'CHECKED',
      text: { text: 'Louder.' },
    });
  });

  it('keeps the fixed text when the language model does not answer', async () => {
    const { service, languageModel, rows } = setup();
    languageModel.ask.mockRejectedValue(new Error('ECONNREFUSED'));
    const { comparison } = await service.create(pair);

    await service.saveResult(comparison.id, result);
    await settled();

    expect(rows[0]).toMatchObject({
      status: 'COMPLETED',
      textStatus: 'FIXED',
      text: { text: 'Fixed.' },
    });
  });

  it('does not ask when the language model is switched off', async () => {
    const { service, languageModel, rows } = setup({ enabled: false });
    const { comparison } = await service.create(pair);

    await service.saveResult(comparison.id, result);

    expect(languageModel.ask).not.toHaveBeenCalled();
    expect(rows[0].textStatus).toBe('FIXED');
  });
});

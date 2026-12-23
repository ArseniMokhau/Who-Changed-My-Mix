import {
  BadRequestException,
  Inject,
  Injectable,
  NotFoundException,
  ServiceUnavailableException,
} from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { In, IsNull, Not, Repository } from 'typeorm';
import { BLOCKCHAIN_CONFIG } from '../blockchain/blockchain.config';
import type { BlockchainConfig } from '../blockchain/blockchain.config';
import { BlockchainService } from '../blockchain/blockchain.service';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import { sha256Hex } from '../blockchain/file-hash';
import { isSignedByAuthor } from '../blockchain/version-signature';
import type {
  SignatureRequest,
  VersionMessage,
} from '../blockchain/version-signature';
import { StorageService } from '../storage/storage.service';
import { StandardCopyService } from './standard-copy.service';
import { Track } from './track.entity';
import { TracksService } from './tracks.service';
import { toVersionResponse } from './version.dto';
import type { VersionResponse } from './version.dto';
import { Version } from './version.entity';
import { buildMetadata } from './version-metadata';
import { changeTypeProblem, parentProblems } from './version-rules';
import type { NewVersion } from './version-rules';

const UNIQUE_VIOLATION = '23505';

export function messageOf(version: Version): VersionMessage {
  return {
    fileHash: version.fileHash,
    parents: version.parentHashes,
    metadataHash: version.metadataHash,
    author: version.authorAddress,
  };
}

@Injectable()
export class VersionsService {
  constructor(
    @InjectRepository(Version) private readonly versions: Repository<Version>,
    private readonly tracks: TracksService,
    private readonly blockchain: BlockchainService,
    private readonly storage: StorageService,
    private readonly standardCopies: StandardCopyService,
    @Inject(BLOCKCHAIN_CONFIG) private readonly config: BlockchainConfig,
  ) {}

  /**
   * Stores the file, its standard copy and its metadata, and saves the version without a
   * signature. It only counts once its author has signed it.
   */
  async propose(
    trackId: string,
    file: Express.Multer.File,
    input: NewVersion,
  ): Promise<Version> {
    const track = await this.tracks.get(trackId);
    const parents = await this.findParents(track, input.parentIds);
    const fileHash = sha256Hex(file.buffer);
    await this.refuseRegistered(fileHash);

    const { wav, copy } = await this.standardCopies.make(file.buffer);
    const problem = changeTypeProblem(input.changeType, copy.sha256, parents);
    if (problem) {
      throw new BadRequestException([problem]);
    }

    const createdAt = new Date();
    const parentHashes = parents.map((parent) => parent.fileHash);
    const metadata = buildMetadata({
      track,
      version: input,
      createdAt,
      file: {
        name: file.originalname,
        sizeBytes: file.size,
        sha256: fileHash,
        uri: this.storage.uri('original', fileHash),
      },
      audio: { ...copy, uri: this.storage.uri('standard', copy.sha256) },
      parentHashes,
    });
    const metadataHash = sha256Hex(metadata);
    try {
      await this.storage.put('original', fileHash, file.buffer);
      await this.storage.put('standard', copy.sha256, wav);
      await this.storage.put('metadata', metadataHash, metadata);
    } catch (error) {
      throw storageDown(error);
    }

    const { id } = await this.versions.save(
      this.versions.create({
        trackId,
        artifactType: input.artifactType,
        changeType: input.changeType,
        description: input.description,
        source: input.source,
        authorName: input.authorName,
        authorAddress: input.authorAddress,
        originalFileName: file.originalname,
        fileHash,
        audioHash: copy.sha256,
        metadataHash,
        parentHashes,
        durationSec: copy.durationSec,
        createdAt,
      }),
    );
    return this.get(id); // with every column as the database has it
  }

  /** Accepts only the author's signature. Sending it again for a failed version starts over. */
  async sign(id: string, signature: string): Promise<Version> {
    const version = await this.get(id);
    const restart = version.status === RegistrationStatus.Failed;
    if (version.signature !== null && !restart) {
      return version;
    }
    const request = await this.requestFor(version);
    if (!request) {
      throw new ServiceUnavailableException(
        'No contract is deployed, so the signature cannot be checked.',
      );
    }
    if (!isSignedByAuthor(request, signature)) {
      throw new BadRequestException([
        `This is not a signature of this version by ${version.authorAddress}.`,
      ]);
    }
    if (!restart) {
      await this.refuseRegistered(version.fileHash);
    }
    try {
      await this.versions.update(id, {
        signature,
        signedAt: new Date(),
        status: RegistrationStatus.Pending,
        attempts: 0,
        lastError: null,
      });
    } catch (error) {
      // Two people signed the same file at the same moment.
      if ((error as { code?: string }).code === UNIQUE_VIOLATION) {
        await this.refuseRegistered(version.fileHash);
      }
      throw error;
    }
    return this.get(id);
  }

  async get(id: string): Promise<Version> {
    const version = await this.versions.findOne({ where: { id } });
    if (!version) {
      throw new NotFoundException(`Version ${id} not found.`);
    }
    return version;
  }

  /** All versions of a track, oldest first, also those without a signature. */
  ofTrack(trackId: string): Promise<Version[]> {
    return this.versions.find({
      where: { trackId },
      order: { createdAt: 'ASC' },
    });
  }

  /** Signed versions with this exact file, or with the same sound. */
  findSigned(by: { fileHash: string } | { audioHash: string }) {
    return this.versions.find({
      where: { ...by, signature: Not(IsNull()) },
      order: { createdAt: 'ASC' },
    });
  }

  /** The stored JSON, byte for byte, so that its hash can be checked. */
  async metadata(id: string): Promise<Buffer> {
    const { metadataHash } = await this.get(id);
    let metadata: Buffer | null;
    try {
      metadata = await this.storage.read('metadata', metadataHash);
    } catch (error) {
      throw storageDown(error);
    }
    if (!metadata) {
      throw new NotFoundException(`The metadata of version ${id} is missing.`);
    }
    return metadata;
  }

  /** Response DTOs, with confirmations counted against the current block. */
  async describe(versions: Version[]): Promise<VersionResponse[]> {
    const currentBlock = versions.some((v) => v.blockNumber !== null)
      ? await this.blockchain.getBlockNumber().catch(() => null)
      : null;
    return Promise.all(
      versions.map(async (version) =>
        toVersionResponse(version, {
          currentBlock,
          requiredConfirmations: this.config.confirmations,
          signatureRequest:
            version.signature === null ||
            version.status === RegistrationStatus.Failed
              ? await this.requestFor(version)
              : null,
        }),
      ),
    );
  }

  private requestFor(version: Version): Promise<SignatureRequest | null> {
    return this.blockchain
      .getSignatureRequest(messageOf(version))
      .catch(() => null);
  }

  private async findParents(track: Track, ids: string[]): Promise<Version[]> {
    const found =
      ids.length === 0 ? [] : await this.versions.findBy({ id: In(ids) });
    const problems = parentProblems(ids, found, track.id);
    if (problems.length > 0) {
      throw new BadRequestException(problems);
    }
    return ids.map((id) => found.find((v) => v.id === id)!);
  }

  private async refuseRegistered(fileHash: string): Promise<void> {
    const [existing] = await this.findSigned({ fileHash });
    if (existing) {
      throw new BadRequestException([
        `This exact file is already registered as version ${existing.id} by ${existing.authorName}.`,
      ]);
    }
  }
}

function storageDown(error: unknown): ServiceUnavailableException {
  return new ServiceUnavailableException(
    `The file storage cannot be reached: ${(error as Error).message}`,
  );
}

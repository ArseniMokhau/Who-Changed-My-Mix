import { BadRequestException } from '@nestjs/common';
import { RegistrationStatus } from '../blockchain/chain-entry.entity';
import type { ChainVersion } from '../blockchain/blockchain.service';
import { normalizeAddress } from '../blockchain/version-signature';
import { ARTIFACT_TYPES, CHANGE_TYPES } from './version.entity';
import type { ArtifactType, ChangeType, Version } from './version.entity';

export const MAX_PARENTS = 32;
const MAX_TEXT = 500;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export interface NewTrack {
  title: string;
  artist: string | null;
}

export interface NewVersion {
  artifactType: ArtifactType;
  changeType: ChangeType;
  description: string | null;
  source: string | null;
  authorName: string;
  authorAddress: string;
  parentIds: string[];
}

type Fields = Record<string, unknown>;

/** Reads text fields and remembers every problem, so that a 400 can list them all. */
class FieldReader {
  readonly problems: string[] = [];
  private readonly fields: Fields;

  constructor(body: unknown) {
    this.fields =
      typeof body === 'object' && body !== null ? (body as Fields) : {};
  }

  optional(name: string): string | null {
    const value = this.fields[name];
    if (value === undefined || value === null) return null;
    if (typeof value !== 'string' || value.trim().length > MAX_TEXT) {
      this.problems.push(
        `${name} must be text of at most ${MAX_TEXT} characters.`,
      );
      return null;
    }
    return value.trim() || null;
  }

  required(name: string): string {
    const before = this.problems.length;
    const value = this.optional(name);
    if (value === null && this.problems.length === before) {
      this.problems.push(`${name} is required.`);
    }
    return value ?? '';
  }

  oneOf<T extends string>(name: string, allowed: readonly T[]): T {
    const value = this.fields[name] as T;
    if (!allowed.includes(value)) {
      this.problems.push(`${name} must be one of ${allowed.join(', ')}.`);
    }
    return value;
  }

  /** A multipart form sends a repeated field as a list and a single one as text. */
  ids(name: string): string[] {
    const value = this.fields[name];
    const list: unknown[] =
      value === undefined || value === ''
        ? []
        : Array.isArray(value)
          ? value
          : [value];
    if (
      !list.every((id): id is string => typeof id === 'string' && UUID.test(id))
    ) {
      this.problems.push(`${name} must be a list of UUIDs.`);
      return [];
    }
    if (new Set(list).size !== list.length) {
      this.problems.push(`${name} must not repeat a version.`);
    }
    return list;
  }

  finish(): void {
    if (this.problems.length > 0) {
      throw new BadRequestException(this.problems);
    }
  }
}

export function parseNewTrack(body: unknown): NewTrack {
  const fields = new FieldReader(body);
  const track = {
    title: fields.required('title'),
    artist: fields.optional('artist'),
  };
  fields.finish();
  return track;
}

/** Validates the form of a new version. Throws 400 with every problem found. */
export function parseNewVersion(body: unknown, hasFile: boolean): NewVersion {
  const fields = new FieldReader(body);
  if (!hasFile) {
    fields.problems.push('An audio file is required in the "file" field.');
  }
  const version = {
    artifactType: fields.oneOf('artifactType', ARTIFACT_TYPES),
    changeType: fields.oneOf('changeType', CHANGE_TYPES),
    description: fields.optional('description'),
    source: fields.optional('source'),
    authorName: fields.required('authorName'),
    authorAddress: fields.required('authorAddress'),
    parentIds: fields.ids('parentIds'),
  };
  if (version.authorAddress) {
    const address = normalizeAddress(version.authorAddress);
    if (address === null) {
      fields.problems.push('authorAddress must be a wallet address.');
    }
    version.authorAddress = address ?? '';
  }
  if (version.parentIds.length > MAX_PARENTS) {
    fields.problems.push(`parentIds must have at most ${MAX_PARENTS} entries.`);
  }
  if (version.changeType === 'initial' && version.parentIds.length > 0) {
    fields.problems.push(
      "changeType 'initial' is only for versions without parents.",
    );
  }
  if (
    CHANGE_TYPES.includes(version.changeType) &&
    version.changeType !== 'initial' &&
    version.parentIds.length === 0
  ) {
    fields.problems.push(
      `changeType '${version.changeType}' needs at least one parent.`,
    );
  }
  fields.finish();
  return version;
}

export function parseSignature(body: unknown): string {
  const signature =
    typeof body === 'object' && body !== null
      ? (body as Fields).signature
      : undefined;
  if (typeof signature !== 'string' || !/^0x[0-9a-f]{130}$/i.test(signature)) {
    throw new BadRequestException([
      'signature must be 65 bytes in hex, starting with 0x.',
    ]);
  }
  return signature;
}

/** Why the versions found cannot be the parents. A parent has to be signed and on its way to the chain. */
export function parentProblems(
  parentIds: string[],
  found: Version[],
  trackId: string,
): string[] {
  const byId = new Map(found.map((v) => [v.id, v]));
  return parentIds.flatMap((id) => {
    const parent = byId.get(id);
    if (!parent) return [`Parent ${id} not found.`];
    if (parent.trackId !== trackId)
      return [`Parent ${id} belongs to another track.`];
    if (parent.signature === null) return [`Parent ${id} is not signed yet.`];
    if (parent.status === RegistrationStatus.Failed)
      return [`Parent ${id} could not be registered on the chain.`];
    return [];
  });
}

/** `metadata` promises that the sound did not change. Unlike the other types, this can be checked right away. */
export function changeTypeProblem(
  changeType: ChangeType,
  audioHash: string,
  parents: Version[],
): string | null {
  const sameAudio = parents.some((parent) => parent.audioHash === audioHash);
  return changeType === 'metadata' && !sameAudio
    ? "changeType is 'metadata', but the sound differs from every parent."
    : null;
}

/**
 * The versions for the next transaction. A child waits until its parents are on their way to the
 * chain or earlier in the same batch. The size counts a version and each of its parents as one,
 * because every parent costs storage on the chain too.
 */
export function pickBatch<T extends Pick<Version, 'fileHash' | 'parentHashes'>>(
  waiting: T[],
  sentHashes: ReadonlySet<string>,
  maxSize: number,
): T[] {
  const known = new Set(sentHashes);
  const batch: T[] = [];
  let size = 0;
  for (const version of waiting) {
    if (!version.parentHashes.every((hash) => known.has(hash))) continue;
    size += 1 + version.parentHashes.length;
    if (size > maxSize && batch.length > 0) break;
    batch.push(version);
    known.add(version.fileHash);
  }
  return batch;
}

/** True when the chain says exactly what the author signed. */
export function matchesChain(version: Version, chain: ChainVersion): boolean {
  return (
    chain.author === version.authorAddress &&
    chain.metadataHash === version.metadataHash &&
    chain.parents.length === version.parentHashes.length &&
    chain.parents.every((hash, i) => hash === version.parentHashes[i])
  );
}

import type { StandardCopy } from './standard-copy.service';
import type { Track } from './track.entity';
import type { NewVersion } from './version-rules';
import type { Version } from './version.entity';

export interface MetadataInput {
  track: Track;
  version: NewVersion;
  createdAt: Date;
  file: { name: string; sizeBytes: number; sha256: string; uri: string };
  audio: StandardCopy & { uri: string };
  parentHashes: string[];
}

function metadataOf(input: MetadataInput) {
  const { track, version, file, audio } = input;
  return {
    schema: 'wcmm-version-1',
    track: { id: track.id, title: track.title, artist: track.artist },
    artifactType: version.artifactType,
    changeType: version.changeType,
    description: version.description,
    source: version.source,
    author: { name: version.authorName, address: version.authorAddress },
    createdAt: input.createdAt.toISOString(),
    file,
    standardCopy: {
      sha256: audio.sha256,
      uri: audio.uri,
      format: audio.format,
      channels: audio.channels,
      durationSec: audio.durationSec,
      madeWith: audio.madeWith,
    },
    parents: input.parentHashes,
  };
}

/**
 * The full description of a version. Its SHA-256 goes to the chain, so these exact bytes are
 * stored and never written again. Paths, passwords and other private details do not belong here.
 */
export function buildMetadata(input: MetadataInput): Buffer {
  return Buffer.from(JSON.stringify(metadataOf(input), null, 2) + '\n', 'utf8');
}

/** The fields in which the database no longer says what the author signed. */
export function changedFields(
  signed: Buffer,
  version: Version,
  track: Track,
): string[] {
  const metadata = JSON.parse(signed.toString('utf8')) as ReturnType<
    typeof metadataOf
  >;
  const pairs: Record<string, [signed: unknown, stored: unknown]> = {
    track: [metadata.track.id, track.id],
    title: [metadata.track.title, track.title],
    artist: [metadata.track.artist, track.artist],
    artifactType: [metadata.artifactType, version.artifactType],
    changeType: [metadata.changeType, version.changeType],
    description: [metadata.description, version.description],
    source: [metadata.source, version.source],
    authorName: [metadata.author.name, version.authorName],
    authorAddress: [metadata.author.address, version.authorAddress],
    createdAt: [metadata.createdAt, version.createdAt.toISOString()],
    fileName: [metadata.file.name, version.originalFileName],
    fileHash: [metadata.file.sha256, version.fileHash],
    audioHash: [metadata.standardCopy.sha256, version.audioHash],
    durationSec: [metadata.standardCopy.durationSec, version.durationSec],
    parentHashes: [metadata.parents.join(), version.parentHashes.join()],
  };
  return Object.keys(pairs).filter((name) => pairs[name][0] !== pairs[name][1]);
}

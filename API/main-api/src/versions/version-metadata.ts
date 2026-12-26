import type { StandardCopy } from './standard-copy.service';
import type { Track } from './track.entity';
import type { NewVersion } from './version-rules';

export interface MetadataInput {
  track: Track;
  version: NewVersion;
  createdAt: Date;
  file: { name: string; sizeBytes: number; sha256: string; uri: string };
  audio: StandardCopy & { uri: string };
  parentHashes: string[];
}

/**
 * The full description of a version. Its SHA-256 goes to the chain, so these exact bytes are
 * stored and never written again. Paths, passwords and other private details do not belong here.
 */
export function buildMetadata(input: MetadataInput): Buffer {
  const { track, version, file, audio } = input;
  const metadata = {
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
  return Buffer.from(JSON.stringify(metadata, null, 2) + '\n', 'utf8');
}

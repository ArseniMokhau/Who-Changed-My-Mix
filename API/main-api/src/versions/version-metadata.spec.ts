import type { Track } from './track.entity';
import { buildMetadata, changedFields } from './version-metadata';
import { Version } from './version.entity';

const createdAt = new Date('2026-12-29T10:00:00.123Z');
const track = {
  id: 'track-1',
  title: 'Song',
  artist: 'Anna',
  createdAt,
} as Track;
const version = Object.assign(new Version(), {
  trackId: 'track-1',
  artifactType: 'mix',
  changeType: 'mix',
  description: 'louder vocals',
  source: 'Reaper',
  authorName: 'Anna',
  authorAddress: '0xAnna',
  originalFileName: 'mix.wav',
  fileHash: '0xfile',
  audioHash: '0xaudio',
  parentHashes: ['0xdrums', '0xbass'],
  durationSec: 40.5,
  createdAt,
});
const signed = buildMetadata({
  track,
  version: { ...version, parentIds: [] },
  createdAt,
  file: { name: 'mix.wav', sizeBytes: 3, sha256: '0xfile', uri: 's3://file' },
  audio: {
    sha256: '0xaudio',
    format: 'wav',
    channels: 2,
    durationSec: 40.5,
    madeWith: 'ffmpeg',
    uri: 's3://audio',
  },
  parentHashes: version.parentHashes,
});

const withVersion = (change: Partial<Version>) =>
  changedFields(signed, Object.assign(new Version(), version, change), track);
const withTrack = (change: Partial<Track>) =>
  changedFields(signed, version, { ...track, ...change });

describe('changedFields', () => {
  it('finds nothing when the database says what was signed', () => {
    expect(withVersion({})).toEqual([]);
  });

  it.each<[string, Partial<Version>]>([
    ['artifactType', { artifactType: 'master' }],
    ['changeType', { changeType: 'edit' }],
    ['description', { description: 'something else' }],
    ['description', { description: null }],
    ['source', { source: 'Audacity' }],
    ['authorName', { authorName: 'Piotr' }],
    ['authorAddress', { authorAddress: '0xPiotr' }],
    ['fileName', { originalFileName: 'other.wav' }],
    ['fileHash', { fileHash: '0xother' }],
    ['audioHash', { audioHash: '0xother' }],
    ['durationSec', { durationSec: 41 }],
    ['parentHashes', { parentHashes: ['0xbass', '0xdrums'] }],
    ['createdAt', { createdAt: new Date('2025-01-01') }],
  ])('names %s when only that was edited', (field, change) => {
    expect(withVersion(change)).toEqual([field]);
  });

  it.each<[string, Partial<Track>]>([
    ['track', { id: 'track-2' }],
    ['title', { title: 'Another song' }],
    ['artist', { artist: null }],
  ])('names %s when only that was edited in the track', (field, change) => {
    expect(withTrack(change)).toEqual([field]);
  });

  it('names every edited field', () => {
    expect(withVersion({ authorName: 'Piotr', source: null })).toEqual([
      'source',
      'authorName',
    ]);
  });
});

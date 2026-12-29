import type { IntegrityCheck, IntegrityMatch, StoredState } from '@/api/types';
import type { Note } from './comparison';
import { matchView } from './format';

/** The answer in one sentence. */
export function integrityHeadline({ match, matches }: IntegrityCheck): Note {
  if (match === 'NONE') {
    return { text: 'This file is not a registered version.', tone: 'neutral', icon: 'info' };
  }
  const { version, track } = matches[0];
  return match === 'EXACT_FILE'
    ? { text: `This is “${version.fileName}” from the track “${track.title}”.`, tone: 'original', icon: 'check' }
    : {
        text: `The sound is that of “${version.fileName}” from the track “${track.title}”, but the file is not the same.`,
        tone: 'modified',
        icon: 'alert',
      };
}

const STORED: Record<StoredState, Omit<Note, 'text'> & { label: string }> = {
  VALID: { label: 'Unchanged', tone: 'original', icon: 'check' },
  CHANGED: { label: 'Changed', tone: 'error', icon: 'error' },
  MISSING: { label: 'Missing', tone: 'error', icon: 'error' },
  UNAVAILABLE: { label: 'Could not be checked', tone: 'neutral', icon: 'info' },
};

/** The fields of API/main-api/src/versions/version-metadata.ts. */
const FIELD_NAME: Record<string, string> = {
  artifactType: 'kind',
  changeType: 'type of change',
  authorName: 'author',
  authorAddress: 'wallet address',
  createdAt: 'date',
  fileName: 'file name',
  fileHash: 'file hash',
  audioHash: 'sound hash',
  durationSec: 'length',
  parentHashes: 'earlier versions',
};

function databaseNote(changedFields: string[]): string {
  return `Not as signed: ${changedFields.map((field) => FIELD_NAME[field] ?? field).join(', ')}`;
}

/** What was checked about the registered version: the chain, the three stored copies and the database. */
export function integrityChecks({ chain, storage, record, changedFields }: IntegrityMatch): (Note & { name: string })[] {
  const view = matchView(chain);
  const stored = (name: string, state: StoredState) => {
    const { label, ...look } = STORED[state];
    return { name, text: label, ...look };
  };
  const database = stored('Database entry', record);
  return [
    { name: 'Blockchain record', text: view.label, tone: view.tone, icon: view.icon },
    stored('Stored file', storage.original),
    stored('Stored sound', storage.standard),
    stored('Stored description', storage.metadata),
    record === 'CHANGED' ? { ...database, text: databaseNote(changedFields) } : database,
  ];
}

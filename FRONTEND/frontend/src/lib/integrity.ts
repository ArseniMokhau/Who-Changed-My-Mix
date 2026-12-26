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

/** What was checked about the registered version: the chain and the three stored copies. */
export function integrityChecks({ chain, storage }: IntegrityMatch): (Note & { name: string })[] {
  const view = matchView(chain);
  const stored = (name: string, state: StoredState) => {
    const { label, ...look } = STORED[state];
    return { name, text: label, ...look };
  };
  return [
    { name: 'Blockchain record', text: view.label, tone: view.tone, icon: view.icon },
    stored('Stored file', storage.original),
    stored('Stored sound', storage.standard),
    stored('Stored description', storage.metadata),
  ];
}

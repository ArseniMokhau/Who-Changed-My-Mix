import type { ArtifactType, ChangeType, VersionStatus } from '@/api/types';
import { songStatusView, type View } from './format';

export const ARTIFACT_NAME: Record<ArtifactType, string> = {
  stem: 'Stem',
  mix: 'Mix',
  master: 'Master',
  draft: 'Draft',
};

export const CHANGE_NAME: Record<ChangeType, string> = {
  initial: 'First version',
  edit: 'Edit (cuts, tempo, pitch)',
  mix: 'Mix (stems, levels, effects)',
  master: 'Master (overall sound)',
  metadata: 'Tags only, same sound',
  other: 'Other',
};

export function versionStatusView(status: VersionStatus): View {
  return status === 'AWAITING_SIGNATURE'
    ? { label: 'Not signed', tone: 'modified', icon: 'alert', detail: 'Uploaded, but the author has not signed it.' }
    : songStatusView(status);
}

/** A version without parents is a first version; one with parents is a change. */
export function changeTypesFor(parentCount: number): ChangeType[] {
  return parentCount === 0 ? ['initial'] : ['edit', 'mix', 'master', 'metadata', 'other'];
}

export function canBeParent(status: VersionStatus): boolean {
  return status !== 'AWAITING_SIGNATURE' && status !== 'FAILED';
}

export function sameAddress(a: string | null, b: string): boolean {
  return a?.toLowerCase() === b.toLowerCase();
}

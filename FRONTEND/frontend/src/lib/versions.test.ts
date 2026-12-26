import { describe, expect, it } from 'vitest';
import type { TrackVersion } from '@/api/types';
import { canBeParent, changeTypesFor, sameAddress, stepsOf, versionStatusView } from './versions';

describe('versions', () => {
  it('offers only change types that the API accepts', () => {
    expect(changeTypesFor(0)).toEqual(['initial']);
    expect(changeTypesFor(2)).not.toContain('initial');
  });

  it('allows parents that are signed and not failed', () => {
    expect(canBeParent('PENDING')).toBe(true);
    expect(canBeParent('CONFIRMED')).toBe(true);
    expect(canBeParent('AWAITING_SIGNATURE')).toBe(false);
    expect(canBeParent('FAILED')).toBe(false);
  });

  it('says clearly when a version is not signed', () => {
    expect(versionStatusView('AWAITING_SIGNATURE').label).toBe('Not signed');
    expect(versionStatusView('CONFIRMED').label).toBe('Confirmed');
  });

  it('puts stems first, then the mix that was made from them', () => {
    const at = (id: string, generation: number) => ({ id, history: { generation } }) as TrackVersion;
    const steps = stepsOf([at('drums', 1), at('mix', 2), at('bass', 1), at('master', 3)]);

    expect(steps.map((step) => step.map((v) => v.id))).toEqual([['drums', 'bass'], ['mix'], ['master']]);
  });

  it('compares addresses without their checksum', () => {
    expect(sameAddress('0xAB', '0xab')).toBe(true);
    expect(sameAddress(null, '0xab')).toBe(false);
  });
});

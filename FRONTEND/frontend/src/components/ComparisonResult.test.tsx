import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import type { ComparisonReport } from '@/api/types';
import { Measurements, Regions } from './ComparisonResult';

const render = (regions: ComparisonReport['regions']) =>
  renderToStaticMarkup(<Regions report={{ regions } as ComparisonReport} durationSec={40} />);

describe('Regions', () => {
  it('says every marked place in words', () => {
    const html = render({ different: [{ start: 30, end: 40 }], cuts: [{ at: 10, missing: -2 }] });

    expect(html).toContain('0:30–0:40: different from the original');
    expect(html).toContain('0:10: 2.0 s added here');
  });

  it('explains an empty strip instead of showing it', () => {
    expect(render({ different: [], cuts: [] })).toContain('No single place stands out');
  });
});

describe('Measurements', () => {
  it('shows no numbers for two different songs', () => {
    expect(renderToStaticMarkup(<Measurements report={{ comparable: false } as ComparisonReport} />)).toBe('');
  });
});

import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import type { AiSegment } from '@/api/types';
import { SegmentChart } from './SegmentChart';

function segment(index: number, probs: AiSegment['probs']): AiSegment {
  return { index, startSec: index * 3, endSec: index * 3 + 3, probs };
}

const SEGMENTS: AiSegment[] = [
  segment(0, { original: 0.9, time_stretch: 0.05, pitch_shift: 0.05 }),
  segment(1, { original: 0.1, time_stretch: 0.8, pitch_shift: 0.1 }),
  segment(2, { original: 0.2, time_stretch: 0.1, pitch_shift: 0.7 }),
];

const count = (html: string, needle: string) => html.split(needle).length - 1;

describe('SegmentChart', () => {
  it('renders one bar per segment', () => {
    const html = renderToStaticMarkup(<SegmentChart segments={SEGMENTS} score={0.6} />);

    expect(count(html, 'data-segment=')).toBe(3);
  });

  it('describes every bar in text: time range, class and confidence', () => {
    const html = renderToStaticMarkup(<SegmentChart segments={SEGMENTS} score={0.6} />);

    expect(html).toContain('0:00–0:03: No signs found, 90% confidence');
    expect(html).toContain('0:03–0:06: Time-stretch, 90% confidence');
    expect(html).toContain('0:06–0:09: Pitch-shift, 80% confidence');
  });

  it('sets each bar height from the confidence and marks its class', () => {
    const html = renderToStaticMarkup(<SegmentChart segments={SEGMENTS} score={0.6} />);

    expect(html).toContain('data-class="time_stretch"');
    expect(html).toContain('height:90%');
  });

  it('shows a text legend for the three classes', () => {
    const html = renderToStaticMarkup(<SegmentChart segments={SEGMENTS} score={0.6} />);

    for (const name of ['– = No signs found', 'Time-stretch', 'Pitch-shift', 'Bar height = model confidence']) {
      expect(html).toContain(name);
    }
  });

  it('never calls a file an original, because the model does not know what is registered', () => {
    const html = renderToStaticMarkup(<SegmentChart segments={SEGMENTS} score={0.6} />);

    expect(html).not.toContain('Original');
    expect(html).not.toContain('>O<');
  });

  it('lists only the classes the model knows in the legend', () => {
    const v2 = [segment(0, { original: 0.1, time_stretch: 0, pitch_shift: 0, resample: 0.9 })];

    expect(renderToStaticMarkup(<SegmentChart segments={v2} score={0.9} />)).toContain('S = Speed change');
    expect(renderToStaticMarkup(<SegmentChart segments={SEGMENTS} score={0.6} />)).not.toContain('Speed change');
  });

  it('shows the time axis and the score against the 0.50 line', () => {
    const html = renderToStaticMarkup(<SegmentChart segments={SEGMENTS} score={0.6} />);

    expect(html).toContain('0:00');
    expect(html).toContain('0:09');
    expect(html).toContain('manipulation score 0.60 · flagged above 0.50');
  });

  it('shows an empty state without segments', () => {
    for (const empty of [null, []]) {
      const html = renderToStaticMarkup(<SegmentChart segments={empty} score={null} />);
      expect(count(html, 'data-segment=')).toBe(0);
      expect(html).toContain('No segment data for this check');
    }
  });
});

import { countByStatus } from './song-counts';
import { SongStatus } from './song.entity';

describe('countByStatus', () => {
  it('reports every status, with 0 for statuses without songs', () => {
    expect(
      countByStatus([
        { status: SongStatus.Confirmed, count: '12' },
        { status: SongStatus.Pending, count: '3' },
      ]),
    ).toEqual({
      [SongStatus.Pending]: 3,
      [SongStatus.Submitted]: 0,
      [SongStatus.Confirmed]: 12,
      [SongStatus.Failed]: 0,
    });
  });

  it('is all zeros for an empty table', () => {
    expect(countByStatus([])).toEqual({
      [SongStatus.Pending]: 0,
      [SongStatus.Submitted]: 0,
      [SongStatus.Confirmed]: 0,
      [SongStatus.Failed]: 0,
    });
  });
});

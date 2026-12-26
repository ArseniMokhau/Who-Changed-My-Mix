import { describeHistory } from './history';

const version = (id: string, parents: string[] = [], signed = true) => ({
  id,
  fileHash: `hash-${id}`,
  parentHashes: parents.map((p) => `hash-${p}`),
  signature: signed ? '0xsigned' : null,
});

describe('describeHistory', () => {
  it('follows stems into a mix, a master and an edit of the mix', () => {
    const history = describeHistory([
      version('drums'),
      version('bass'),
      version('mix', ['drums', 'bass']),
      version('master', ['mix']),
      version('edit', ['mix']),
    ]);

    expect(history.get('drums')).toEqual({
      generation: 1,
      parentIds: [],
      childIds: ['mix'],
      isLatest: false,
    });
    expect(history.get('mix')).toEqual({
      generation: 2,
      parentIds: ['drums', 'bass'],
      childIds: ['master', 'edit'],
      isLatest: false,
    });
    expect(history.get('master')).toMatchObject({
      generation: 3,
      isLatest: true,
    });
  });

  it('does not let an unsigned version change the position of the others', () => {
    const history = describeHistory([
      version('mix'),
      version('proposal', ['mix'], false),
    ]);

    expect(history.get('mix')).toMatchObject({ childIds: [], isLatest: true });
    expect(history.get('proposal')).toMatchObject({
      generation: 2,
      isLatest: false,
    });
  });
});

import type { Version } from './version.entity';

export interface HistoryPosition {
  /** 1 for a version without parents, otherwise one more than its deepest parent. */
  generation: number;
  parentIds: string[];
  childIds: string[];
  /** True when no signed version was made from this one. */
  isLatest: boolean;
}

/** Where every version stands in the history of its track. Expects all versions of one track. */
export function describeHistory(
  versions: Pick<Version, 'id' | 'fileHash' | 'parentHashes' | 'signature'>[],
): Map<string, HistoryPosition> {
  const signed = versions.filter((v) => v.signature !== null);
  const byHash = new Map(signed.map((v) => [v.fileHash, v]));
  const generations = new Map<string, number>();

  // Parents exist before their children, so there are no circles.
  const generationOf = (
    version: Pick<Version, 'id' | 'parentHashes'>,
  ): number => {
    const known = generations.get(version.id);
    if (known !== undefined) return known;
    const parents = version.parentHashes.flatMap(
      (hash) => byHash.get(hash) ?? [],
    );
    const generation = 1 + Math.max(0, ...parents.map(generationOf));
    generations.set(version.id, generation);
    return generation;
  };

  return new Map(
    versions.map((version) => {
      const childIds =
        version.signature === null
          ? []
          : signed
              .filter((v) => v.parentHashes.includes(version.fileHash))
              .map((v) => v.id);
      return [
        version.id,
        {
          generation: generationOf(version),
          parentIds: version.parentHashes.flatMap(
            (hash) => byHash.get(hash)?.id ?? [],
          ),
          childIds,
          isLatest: version.signature !== null && childIds.length === 0,
        },
      ];
    }),
  );
}

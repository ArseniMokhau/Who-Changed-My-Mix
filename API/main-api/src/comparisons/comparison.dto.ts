import type { Version } from '../versions/version.entity';
import type { ChangeType } from '../versions/version.entity';
import type {
  Comparison,
  ComparisonStatus,
  TextStatus,
} from './comparison.entity';
import type { ComparisonReport, ReportText } from './comparison-result';
import { currentTextStatus } from './comparison-rules';

export interface ComparedFile {
  /** Null for an uploaded file that is not registered. */
  versionId: string | null;
  fileName: string;
  authorName: string | null;
  /** What the author says was done, to be read next to the measurement. */
  changeType: ChangeType | null;
  /** Only for a version, because an uploaded file is not kept. */
  durationSec: number | null;
}

export interface ComparisonResponse {
  id: string;
  trackId: string;
  original: ComparedFile;
  suspect: ComparedFile;
  /** True when the suspect names the original as a parent, so its change type is about this pair. */
  isDirectChild: boolean;
  status: ComparisonStatus;
  error: string | null;
  report: ComparisonReport | null;
  text: ReportText | null;
  textStatus: TextStatus;
  createdAt: string;
}

function comparedVersion(version: Version): ComparedFile {
  return {
    versionId: version.id,
    fileName: version.originalFileName,
    authorName: version.authorName,
    changeType: version.changeType,
    durationSec: version.durationSec,
  };
}

export function toComparisonResponse(
  comparison: Comparison,
  original: Version,
  suspect: Version | null,
  now = new Date(),
): ComparisonResponse {
  return {
    id: comparison.id,
    trackId: original.trackId,
    original: comparedVersion(original),
    suspect: suspect
      ? comparedVersion(suspect)
      : {
          versionId: null,
          fileName: comparison.suspectFileName,
          authorName: null,
          changeType: null,
          durationSec: null,
        },
    isDirectChild: suspect?.parentHashes.includes(original.fileHash) ?? false,
    status: comparison.status,
    error: comparison.error,
    report: comparison.report,
    text: comparison.text,
    textStatus: currentTextStatus(comparison, now),
    createdAt: comparison.createdAt.toISOString(),
  };
}

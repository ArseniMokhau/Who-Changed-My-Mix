import type { EditLabel, Verification } from '@/api/types';
import { formatScore, matchView, THRESHOLD } from './format';
import { aiOutcome, type IconName, type Tone } from './headline';
import { segmentVerdict } from './segments';

export interface Step {
  kicker: string;
  title: string;
  detail: string;
  tone: Tone;
  icon: IconName;
}

function registryDetail(v: Verification): string {
  const song = v.blockchain.matchedSong;
  const proof = v.blockchain.proof;
  if (v.blockchain.match === 'REGISTERED' && song) {
    const where = proof ? `, block ${proof.blockNumber.toLocaleString('en-US')}` : '';
    return `Matches “${song.title}”${song.artist ? ` by ${song.artist}` : ''}${where}.`;
  }
  return matchView(v.blockchain.match).detail;
}

/** The four tiles of the result card: hash → registry → model → verdict. */
export function resultSteps(v: Verification, now: Date): Step[] {
  const match = matchView(v.blockchain.match);
  const outcome = aiOutcome(v.ai, v.createdAt, now);
  const segments = v.ai.segments?.length ?? 0;
  const score = v.ai.score === null ? null : formatScore(v.ai.score);
  const line = formatScore(THRESHOLD);

  const hashed: Step = {
    kicker: 'Step 1',
    title: 'Hashed the file',
    detail: 'SHA-256 of the exact bytes you dropped.',
    tone: 'neutral',
    icon: 'check',
  };
  const registry: Step = {
    kicker: 'Step 2',
    title: match.label,
    detail: registryDetail(v),
    tone: match.tone,
    icon: match.icon,
  };

  let model: Step;
  let verdict: Step;
  switch (outcome.kind) {
    case 'pending':
      model = { kicker: 'Step 3', title: 'Listening…', detail: 'Turning 3-second segments into spectrograms and classifying them.', tone: 'neutral', icon: 'clock' };
      verdict = { kicker: 'Verdict', title: 'Waiting for the model', detail: 'The verdict appears when the analysis is done.', tone: 'neutral', icon: 'clock' };
      break;
    case 'stalled':
      model = { kicker: 'Step 3', title: 'No answer yet', detail: 'Nothing from the AI worker for 2 minutes.', tone: 'neutral', icon: 'clock' };
      verdict = { kicker: 'Verdict', title: 'No verdict yet', detail: 'The analysis has not finished.', tone: 'neutral', icon: 'clock' };
      break;
    case 'failed':
      model = { kicker: 'Step 3', title: 'Analysis failed', detail: v.ai.error ?? 'The AI worker reported a failure.', tone: 'error', icon: 'error' };
      verdict = { kicker: 'Verdict', title: 'No verdict', detail: 'The analysis did not finish.', tone: 'neutral', icon: 'info' };
      break;
    case 'clean':
    case 'modified': {
      model = {
        kicker: 'Step 3',
        title: 'Model listened',
        detail:
          segments > 0
            ? `${segments} segments × 3 s turned into spectrograms and classified.`
            : 'The audio was turned into spectrograms and classified.',
        tone: 'neutral',
        icon: 'check',
      };
      const scoreText = score === null ? 'No score reported.' : null;
      verdict =
        outcome.kind === 'modified'
          ? {
              kicker: 'Verdict',
              title: 'Speed or pitch probably changed',
              detail: `${scoreText ?? `Score ${score}, above the ${line} line.`} Closest match: ${EDIT_NAME[outcome.label]}, but the exact type is uncertain.`,
              tone: 'modified',
              icon: 'alert',
            }
          : {
              kicker: 'Verdict',
              title: 'No signs of speed or pitch changes',
              detail: scoreText ?? `Score ${score}, below the ${line} line.`,
              tone: 'neutral',
              icon: 'info',
            };
    }
  }
  return [hashed, registry, model, verdict];
}

const REGISTRY_CLAUSE: Record<string, string> = {
  PENDING: 'The file is registered, but its registration is not confirmed on the chain yet',
  NOT_REGISTERED: 'The exact bytes are not in the registry',
  CHAIN_MISMATCH: 'The database lists this file, but the chain has no record of it',
  CHAIN_UNAVAILABLE: 'The chain could not be reached to check the registry',
  null: 'The file was not checked against the registry',
};

/** The model often confuses these three, so the panel names one only as the closest match. */
const EDIT_NAME: Record<EditLabel, string> = {
  time_stretch: 'time-stretching',
  pitch_shift: 'pitch-shifting',
  resample: 'a plain speed change',
};

const segmentsText = (n: number) => `${n} segment${n === 1 ? '' : 's'}`;

/** The sentence under the headline: what each check found, in more detail. */
export function summary(v: Verification, now: Date): string {
  const song = v.blockchain.matchedSong;
  const registry =
    v.blockchain.match === 'REGISTERED' && song
      ? `These exact bytes are registered as “${song.title}”${song.artist ? ` by ${song.artist}` : ''}`
      : (REGISTRY_CLAUSE[String(v.blockchain.match)] ?? REGISTRY_CLAUSE.null);

  const outcome = aiOutcome(v.ai, v.createdAt, now);
  const segments = v.ai.segments ?? [];
  switch (outcome.kind) {
    case 'pending':
      return `${registry}; the model is still listening.`;
    case 'stalled':
      return `${registry}; the model has not answered for 2 minutes.`;
    case 'failed':
      return `${registry}; the AI analysis failed.`;
    case 'clean':
      return segments.length > 0
        ? `${registry}, and the model found no signs of speed or pitch changes in ${segmentsText(segments.length)}.`
        : `${registry}, and the model found no signs of speed or pitch changes.`;
    case 'modified': {
      const heard = segments.filter((s) => segmentVerdict(s).label !== 'original').length;
      return segments.length > 0
        ? `${registry}, and the model heard signs of a speed or pitch change in ${heard} of ${segmentsText(segments.length)}.`
        : `${registry}, and the model heard signs of a speed or pitch change.`;
    }
  }
}

/** Plain explanations for the states that need one. */
export function explanations(v: Verification, now: Date): string[] {
  const notes: string[] = [];
  if (v.blockchain.match === 'CHAIN_MISMATCH') {
    notes.push(
      'Our database lists this file as registered, but the blockchain has no record of it. This usually means the local test chain was restarted, which wipes it. Register the original again to restore its proof.',
    );
  }
  if (v.blockchain.match === 'CHAIN_UNAVAILABLE') {
    notes.push(
      'The blockchain did not answer, so the registration could not be confirmed. The rest of the check still ran. Verify the file again once the chain is online.',
    );
  }
  const outcome = aiOutcome(v.ai, v.createdAt, now);
  if (outcome.kind === 'failed') {
    notes.push(
      `The AI worker could not analyse this file: ${v.ai.error ?? 'no reason given.'} Check that it is valid audio (WAV, FLAC or MP3) and that the model weights are installed.`,
    );
  }
  if (outcome.kind === 'stalled') {
    notes.push(
      'The AI worker has not answered for more than 2 minutes. It may not be running: start it, then verify the file again.',
    );
  }
  return notes;
}

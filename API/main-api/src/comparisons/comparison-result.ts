import { BadRequestException } from '@nestjs/common';

/** Must match SCOPES in AI/ai-worker/classify.py. */
export const SCOPES = ['edit', 'mix', 'master'] as const;
export type Scope = (typeof SCOPES)[number];

export interface FoundChange {
  type: string;
  scope: Scope;
  confidence: number;
  stem: string | null;
  /** Tempo ratio, semitones, dB, or seconds for cuts and replaced parts. */
  amount: number | null;
  detail: string | null;
  /** No rule named it, but its value was measured. Then `confidence` is that of the silent rule. */
  measured: boolean;
}

/** The JSON of AI/ai-worker/report.py. Only the parts the API looks at are listed. */
export interface ComparisonReport {
  schema: string;
  changes: FoundChange[];
  scopes: Partial<Record<Scope, number>>;
  /** Null when the stems were not separated. */
  changed: number | null;
  unnamed_change: boolean;
  regions: object;
  metrics: object;
}

/** The JSON of AI/ai-worker/describe.py. */
export interface ReportText {
  text: string;
  sentences: {
    text: string;
    source: string;
    confidence: number;
    written_by: string;
  }[];
}

/** What the language model has to answer. The worker prepares it and later checks the answer. */
export interface TextQuestion {
  messages: { role: string; content: string }[];
  schema: Record<string, unknown>;
}

export type WorkerResult =
  | {
      status: 'completed';
      report: ComparisonReport;
      text: ReportText;
      question: TextQuestion | null;
    }
  | { status: 'failed'; error: string };

type Fields = Record<string, unknown>;

const isObject = (value: unknown): value is Fields =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const isShare = (value: unknown): boolean =>
  typeof value === 'number' && value >= 0 && value <= 1;

const isTextOrNull = (value: unknown): boolean =>
  value === null || typeof value === 'string';

function changeProblems(change: unknown, at: string): string[] {
  if (!isObject(change)) return [`${at} must be an object.`];
  const problems: string[] = [];
  if (typeof change.type !== 'string') problems.push(`${at}.type is required.`);
  if (!SCOPES.includes(change.scope as Scope)) {
    problems.push(`${at}.scope must be one of ${SCOPES.join(', ')}.`);
  }
  if (typeof change.measured !== 'boolean') {
    problems.push(`${at}.measured must be true or false.`);
  }
  if (!isShare(change.confidence)) {
    problems.push(`${at}.confidence must be a number from 0 to 1.`);
  }
  if (!isTextOrNull(change.stem)) {
    problems.push(`${at}.stem must be text or null.`);
  }
  if (change.amount !== null && typeof change.amount !== 'number') {
    problems.push(`${at}.amount must be a number or null.`);
  }
  return problems;
}

function reportProblems(report: unknown): string[] {
  if (!isObject(report)) return ['report must be an object.'];
  const problems = ['scopes', 'regions', 'metrics']
    .filter((name) => !isObject(report[name]))
    .map((name) => `report.${name} must be an object.`);
  if (report.changed !== null && !isShare(report.changed)) {
    problems.push('report.changed must be a number from 0 to 1, or null.');
  }
  if (typeof report.unnamed_change !== 'boolean') {
    problems.push('report.unnamed_change must be true or false.');
  }
  if (!Array.isArray(report.changes)) {
    return [...problems, 'report.changes must be a list.'];
  }
  return problems.concat(
    report.changes.flatMap((c, i) => changeProblems(c, `report.changes[${i}]`)),
  );
}

function textProblems(text: unknown): string[] {
  if (!isObject(text)) return ['text must be an object.'];
  const problems: string[] = [];
  if (typeof text.text !== 'string') {
    problems.push('text.text must be text.');
  }
  const sentences: unknown = text.sentences;
  if (
    !Array.isArray(sentences) ||
    !sentences.every(
      (s) =>
        isObject(s) &&
        typeof s.text === 'string' &&
        typeof s.source === 'string',
    )
  ) {
    problems.push('text.sentences must be a list of sentences with a source.');
  }
  return problems;
}

function refuse(problems: string[]): void {
  if (problems.length > 0) {
    throw new BadRequestException(problems);
  }
}

/** Validates what the worker found. Throws 400 with every problem. */
export function parseWorkerResult(body: unknown): WorkerResult {
  if (isObject(body) && body.status === 'failed') {
    return {
      status: 'failed',
      error:
        typeof body.error === 'string' && body.error
          ? body.error
          : 'The worker reported a failure without a reason.',
    };
  }
  if (!isObject(body) || body.status !== 'completed') {
    throw new BadRequestException(["status must be 'completed' or 'failed'."]);
  }
  const problems = [...reportProblems(body.report), ...textProblems(body.text)];
  const question = body.question;
  if (
    question !== null &&
    !(
      isObject(question) &&
      Array.isArray(question.messages) &&
      isObject(question.schema)
    )
  ) {
    problems.push('question must have messages and a schema, or be null.');
  }
  refuse(problems);
  return body as unknown as WorkerResult;
}

/** Validates the text that the worker checked. */
export function parseCheckedText(body: unknown): ReportText {
  const text = isObject(body) ? body.text : undefined;
  refuse(textProblems(text));
  return text as ReportText;
}

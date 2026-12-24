import type { ReactNode } from 'react';
import type { IconName, Tone } from '@/lib/headline';
import { Icon } from './icons';

/** Background and text colour for each tone. Pair with an icon and text, never colour alone. */
export const TONE_SOFT: Record<Tone, string> = {
  original: 'bg-original-bg text-original-fg',
  modified: 'bg-modified-bg text-modified-fg',
  error: 'bg-error-bg text-error-fg',
  neutral: 'bg-neutral-bg text-neutral-fg',
};

/** Tiles: neutral tiles sit on the muted surface, coloured ones on their tone. */
export const TILE_TONE: Record<Tone, string> = {
  original: 'bg-original-bg',
  modified: 'bg-modified-bg',
  error: 'bg-error-bg',
  neutral: 'bg-surface-muted',
};

export const TONE_TEXT: Record<Tone, string> = {
  original: 'text-original-fg',
  modified: 'text-modified-fg',
  error: 'text-error-fg',
  neutral: 'text-muted',
};

export function Badge({ tone, icon, children }: { tone: Tone; icon: IconName; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${TONE_SOFT[tone]}`}
    >
      <Icon name={icon} className="h-3.5 w-3.5" />
      {children}
    </span>
  );
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-2 rounded-xl bg-error-bg p-4 text-sm text-error-fg">
      <Icon name="error" />
      <div className="min-w-0 break-words">
        <p>{error.message}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-1 min-h-11 font-semibold underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-focus"
          >
            Try again
          </button>
        )}
      </div>
    </div>
  );
}

export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-xl border border-dashed border-border-strong bg-surface p-6 text-center text-sm text-muted">
      {children}
    </p>
  );
}

export function LoadingState({ label, rows = 3 }: { label: string; rows?: number }) {
  return (
    <div role="status" aria-label={label} className="space-y-2">
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} className="h-14 animate-pulse rounded-xl bg-surface-muted" />
      ))}
    </div>
  );
}

const focusRing = 'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus';

export const inputClass = `block min-h-11 w-full rounded-lg border border-border-strong bg-surface px-3 py-2 text-sm placeholder:text-muted ${focusRing}`;

export const fileInputClass = `block min-h-11 w-full cursor-pointer rounded-lg border border-border-strong bg-surface text-sm text-muted file:mr-3 file:min-h-11 file:cursor-pointer file:border-0 file:border-r file:border-border file:bg-surface-muted file:px-4 file:text-sm file:font-semibold file:text-foreground ${focusRing}`;

export const buttonClass = `inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-accent px-5 text-sm font-semibold text-accent-foreground transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50 ${focusRing}`;

export const secondaryButtonClass = `inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-border-strong px-4 text-left text-sm font-semibold hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50 ${focusRing}`;

export const linkClass = `inline-flex min-h-11 items-center rounded-md px-3 text-sm text-muted hover:text-foreground ${focusRing}`;

export const focusClass = focusRing;

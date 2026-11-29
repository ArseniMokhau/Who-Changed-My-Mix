'use client';

import { useRef, type KeyboardEvent } from 'react';
import { DropZone } from './DropZone';
import { RegisterForm } from './RegisterForm';
import { focusClass } from './ui';

export type Mode = 'verify' | 'register';

const TABS: { id: Mode; label: string }[] = [
  { id: 'verify', label: 'Verify a file' },
  { id: 'register', label: 'Register an original' },
];

export function Hero({
  mode,
  onModeChange,
  onVerified,
  onRegistered,
}: {
  mode: Mode;
  onModeChange: (mode: Mode) => void;
  onVerified: (id: string) => void;
  onRegistered: (id: string) => void;
}) {
  const tabRefs = useRef<Record<Mode, HTMLButtonElement | null>>({ verify: null, register: null });

  // Arrow keys move between the two tabs, as in the WAI-ARIA tabs pattern.
  function onKeyDown(event: KeyboardEvent) {
    if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight' && event.key !== 'Home' && event.key !== 'End') {
      return;
    }
    event.preventDefault();
    const next: Mode =
      event.key === 'Home' ? 'verify' : event.key === 'End' ? 'register' : mode === 'verify' ? 'register' : 'verify';
    onModeChange(next);
    tabRefs.current[next]?.focus();
  }

  return (
    <section aria-labelledby="hero-title" className="space-y-6 text-center">
      <div className="space-y-3">
        <h1 id="hero-title" className="text-3xl font-bold tracking-tight sm:text-5xl">
          Who changed my mix?
        </h1>
        <p className="mx-auto max-w-xl text-muted">
          Drop a track to check it against the on-chain registry of originals and let the model listen for speed and
          pitch changes.
        </p>
      </div>

      <div
        role="tablist"
        aria-label="What do you want to do?"
        onKeyDown={onKeyDown}
        className="inline-flex rounded-full bg-neutral-bg p-1"
      >
        {TABS.map((tab) => {
          const selected = tab.id === mode;
          return (
            <button
              key={tab.id}
              ref={(element) => {
                tabRefs.current[tab.id] = element;
              }}
              id={`tab-${tab.id}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => onModeChange(tab.id)}
              className={`min-h-11 rounded-full px-4 text-sm font-semibold sm:px-6 ${focusClass} ${
                selected ? 'bg-surface text-foreground shadow-sm' : 'text-neutral-fg hover:text-foreground'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      <div id="panel-verify" role="tabpanel" aria-labelledby="tab-verify" hidden={mode !== 'verify'}>
        <DropZone onVerified={onVerified} />
      </div>
      <div id="panel-register" role="tabpanel" aria-labelledby="tab-register" hidden={mode !== 'register'}>
        <RegisterForm onRegistered={onRegistered} />
      </div>
    </section>
  );
}

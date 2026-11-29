'use client';

import { useState } from 'react';
import { useStoredValue } from '@/lib/use-stored-value';
import { Header } from './Header';
import { Hero, type Mode } from './Hero';
import { LatestRegistration } from './LatestRegistration';
import { RecentChecks } from './RecentChecks';
import { ResultCard } from './ResultCard';
import { StatsRow } from './StatsRow';

/** Moves keyboard and screen-reader focus to the result, which also scrolls it into view. */
function focusResult() {
  requestAnimationFrame(() => document.getElementById('result')?.focus());
}

export function Dashboard() {
  const [mode, setMode] = useState<Mode>('verify');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [latestRegistrationId, setLatestRegistrationId] = useStoredValue('audio-vips:latest-registration');

  function showResult(id: string) {
    setSelectedId(id);
    focusResult();
  }

  return (
    <>
      <Header />
      <main id="top" className="mx-auto w-full max-w-[1080px] space-y-8 px-4 py-8 sm:py-12">
        <Hero mode={mode} onModeChange={setMode} onVerified={showResult} onRegistered={setLatestRegistrationId} />
        {selectedId && <ResultCard verificationId={selectedId} />}
        <StatsRow />
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
          <RecentChecks selectedId={selectedId} onSelect={showResult} />
          <LatestRegistration latestId={latestRegistrationId} />
        </div>
      </main>
    </>
  );
}

'use client';

import { useState } from 'react';
import { useTrackHistory } from '@/api/hooks';
import { useStoredValue } from '@/lib/use-stored-value';
import { connectWallet, getWallet } from '@/lib/wallet';
import { CompareForm } from './CompareForm';
import { Header } from './Header';
import { TrackPicker } from './TrackPicker';
import { buttonClass, EmptyState, ErrorState, LoadingState } from './ui';
import { VersionForm } from './VersionForm';
import { VersionList } from './VersionList';

function WalletBar({ address, onConnect }: { address: string | null; onConnect: (address: string) => void }) {
  const [error, setError] = useState<Error | null>(null);

  async function connect() {
    setError(null);
    try {
      onConnect(await connectWallet(getWallet()));
    } catch (problem) {
      setError(problem as Error);
    }
  }

  return (
    <div className="space-y-3" aria-live="polite">
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" onClick={connect} className={buttonClass}>
          {address ? 'Change account' : 'Connect wallet'}
        </button>
        <p className="min-w-0 break-all text-sm text-muted">
          {address ? `You sign as ${address}` : 'Your wallet signs as the author. Signing is free.'}
        </p>
      </div>
      {error && <ErrorState error={error} />}
    </div>
  );
}

function TrackVersions({ trackId, address }: { trackId: string; address: string | null }) {
  const track = useTrackHistory(trackId);

  if (track.isPending) return <LoadingState label="Loading the track" />;
  if (track.isError) return <ErrorState error={track.error} onRetry={() => track.refetch()} />;
  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
      <div className="min-w-0 space-y-8">
        <VersionForm key={trackId} track={track.data} address={address} />
        {track.data.versions.length > 0 && <CompareForm key={`compare-${trackId}`} track={track.data} />}
      </div>
      <VersionList track={track.data} address={address} />
    </div>
  );
}

/** The history of a track: registering versions, signed by their authors, and comparing them. */
export function Versions() {
  const [address, setAddress] = useState<string | null>(null);
  const [trackId, setTrackId] = useStoredValue('audio-vips:track');

  return (
    <>
      <Header />
      <main className="mx-auto w-full max-w-[1080px] space-y-8 px-4 py-8 sm:py-12">
        <div className="space-y-2">
          <h1 className="text-2xl font-semibold sm:text-3xl">Versions of a track</h1>
          <p className="text-muted">
            Register stems, mixes and masters. Each one is signed by its author and linked to the versions it was made from.
          </p>
        </div>
        <WalletBar address={address} onConnect={setAddress} />
        <TrackPicker trackId={trackId} onPick={setTrackId} />
        {trackId ? (
          <TrackVersions trackId={trackId} address={address} />
        ) : (
          <EmptyState>Choose a track or create one to see its versions.</EmptyState>
        )}
      </main>
    </>
  );
}

'use client';

import { useState, type FormEvent } from 'react';
import type { TrackHistory } from '@/api/types';
import { useCompare } from '@/lib/use-compare';
import { ARTIFACT_NAME } from '@/lib/versions';
import { buttonClass, ErrorState, fileInputClass, inputClass } from './ui';

const labelClass = 'mb-1.5 block text-sm font-semibold';
const A_FILE = 'file';

/** Compares a version of the track with another version, or with a file that is not registered. */
export function CompareForm({ track, file: givenFile }: { track: TrackHistory; file?: File }) {
  const versions = track.versions;
  const [originalId, setOriginalId] = useState(versions[0].id);
  const [suspectId, setSuspectId] = useState(versions.length > 1 ? versions[versions.length - 1].id : A_FILE);
  const [chosenFile, setChosenFile] = useState<File | null>(null);
  const { compare, busy, error } = useCompare();

  const suspect = givenFile ?? (suspectId === A_FILE ? chosenFile : suspectId);
  const ready = suspect !== null && suspect !== originalId && !busy;
  const options = versions.map((version) => (
    <option key={version.id} value={version.id}>
      {ARTIFACT_NAME[version.artifactType]}: {version.fileName}
    </option>
  ));

  function submit(event: FormEvent) {
    event.preventDefault();
    if (suspect && ready) compare(originalId, suspect);
  }

  return (
    <form
      onSubmit={submit}
      aria-labelledby="compare-title"
      className="min-w-0 space-y-4 rounded-2xl border border-border bg-surface p-5 sm:p-6"
    >
      <h2 id="compare-title" className="text-lg font-semibold">
        What was changed?
      </h2>
      <div>
        <label htmlFor="compare-original" className={labelClass}>
          Original version
        </label>
        <select
          id="compare-original"
          value={originalId}
          onChange={(event) => setOriginalId(event.target.value)}
          className={inputClass}
        >
          {options}
        </select>
      </div>
      {!givenFile && (
        <div>
          <label htmlFor="compare-suspect" className={labelClass}>
            Compare it with
          </label>
          <select
            id="compare-suspect"
            value={suspectId}
            onChange={(event) => setSuspectId(event.target.value)}
            className={inputClass}
          >
            {options}
            <option value={A_FILE}>A file from my computer</option>
          </select>
        </div>
      )}
      {!givenFile && suspectId === A_FILE && (
        <div>
          <label htmlFor="compare-file" className={labelClass}>
            File to compare <span className="font-normal text-muted">(it is not registered)</span>
          </label>
          <input
            id="compare-file"
            type="file"
            accept=".wav,.aif,.aiff,.flac,.mp3,.ogg"
            onChange={(event) => setChosenFile(event.target.files?.[0] ?? null)}
            className={fileInputClass}
          />
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" disabled={!ready} className={buttonClass}>
          {busy ? 'Starting…' : 'Compare'}
        </button>
        {suspect === originalId && <p className="text-sm text-muted">Choose two different versions.</p>}
      </div>
      {error && <ErrorState error={error} />}
    </form>
  );
}

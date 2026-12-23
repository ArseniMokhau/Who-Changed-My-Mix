'use client';

import { useRef, useState, type FormEvent } from 'react';
import { useProposeVersion, useSignVersion } from '@/api/hooks';
import type { ArtifactType, ChangeType, TrackHistory } from '@/api/types';
import { ARTIFACT_NAME, canBeParent, CHANGE_NAME, changeTypesFor } from '@/lib/versions';
import { Icon } from './icons';
import { buttonClass, ErrorState, fileInputClass, inputClass } from './ui';

const labelClass = 'mb-1.5 block text-sm font-semibold';

/** Uploads a version and asks the wallet for the author's signature right away. */
export function VersionForm({ track, address }: { track: TrackHistory; address: string | null }) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [artifactType, setArtifactType] = useState<ArtifactType>('stem');
  const [changeType, setChangeType] = useState<ChangeType>('initial');
  const [authorName, setAuthorName] = useState('');
  const [source, setSource] = useState('');
  const [description, setDescription] = useState('');
  const [parentIds, setParentIds] = useState<string[]>([]);
  const propose = useProposeVersion();
  const sign = useSignVersion();

  const parents = track.versions.filter((v) => canBeParent(v.status));
  const changeTypes = changeTypesFor(parentIds.length);
  // The version may have been signed from the list in the meantime.
  const stillUnsigned = track.versions.some(
    (v) => v.id === sign.variables?.version.id && v.status === 'AWAITING_SIGNATURE',
  );
  const busy = propose.isPending || sign.isPending;
  const ready = file !== null && authorName.trim() !== '' && address !== null && !busy;

  function toggleParent(id: string) {
    const next = parentIds.includes(id) ? parentIds.filter((p) => p !== id) : [...parentIds, id];
    setParentIds(next);
    const allowed = changeTypesFor(next.length);
    if (!allowed.includes(changeType)) {
      setChangeType(allowed[0]);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!file || !address || !ready) return;
    sign.reset();
    propose.mutate(
      {
        trackId: track.id,
        file,
        artifactType,
        changeType,
        authorName: authorName.trim(),
        authorAddress: address,
        source: source.trim(),
        description: description.trim(),
        parentIds,
      },
      {
        onSuccess: (version) => {
          sign.mutate({ version, file });
          setFile(null);
          setDescription('');
          setParentIds([]);
          setChangeType('initial');
          if (fileInput.current) fileInput.current.value = '';
        },
      },
    );
  }

  return (
    <form
      onSubmit={submit}
      aria-labelledby="version-form-title"
      className="min-w-0 space-y-4 self-start rounded-2xl border border-border bg-surface p-5 sm:p-6"
    >
      <h2 id="version-form-title" className="text-lg font-semibold">
        Add a version
      </h2>
      <div>
        <label htmlFor="version-file" className={labelClass}>
          Audio file
        </label>
        <input
          id="version-file"
          ref={fileInput}
          type="file"
          accept=".wav,.aif,.aiff,.flac,.mp3,.ogg"
          required
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          className={fileInputClass}
        />
      </div>
      {parents.length > 0 && (
        <fieldset>
          <legend className={labelClass}>Made from</legend>
          <div className="max-h-56 overflow-y-auto rounded-lg border border-border-strong px-3">
            {parents.map((parent) => (
              <label key={parent.id} className="flex min-h-11 cursor-pointer items-center gap-3 text-sm">
                <input
                  type="checkbox"
                  checked={parentIds.includes(parent.id)}
                  onChange={() => toggleParent(parent.id)}
                  className="h-5 w-5 shrink-0 accent-accent"
                />
                <span className="min-w-0 break-words">
                  {ARTIFACT_NAME[parent.artifactType]}: {parent.fileName}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="version-type" className={labelClass}>
            Type
          </label>
          <select
            id="version-type"
            value={artifactType}
            onChange={(event) => setArtifactType(event.target.value as ArtifactType)}
            className={inputClass}
          >
            {Object.entries(ARTIFACT_NAME).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="version-change" className={labelClass}>
            What changed
          </label>
          <select
            id="version-change"
            value={changeType}
            onChange={(event) => setChangeType(event.target.value as ChangeType)}
            className={inputClass}
          >
            {changeTypes.map((value) => (
              <option key={value} value={value}>
                {CHANGE_NAME[value]}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="version-author" className={labelClass}>
            Author
          </label>
          <input
            id="version-author"
            required
            maxLength={500}
            autoComplete="name"
            value={authorName}
            onChange={(event) => setAuthorName(event.target.value)}
            className={inputClass}
          />
        </div>
        <div>
          <label htmlFor="version-source" className={labelClass}>
            Source <span className="font-normal text-muted">(optional)</span>
          </label>
          <input
            id="version-source"
            maxLength={500}
            placeholder="For example: Reaper export"
            value={source}
            onChange={(event) => setSource(event.target.value)}
            className={inputClass}
          />
        </div>
      </div>
      <div>
        <label htmlFor="version-description" className={labelClass}>
          Description <span className="font-normal text-muted">(optional)</span>
        </label>
        <input
          id="version-description"
          maxLength={500}
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          className={inputClass}
        />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" disabled={!ready} className={buttonClass}>
          {propose.isPending ? 'Uploading…' : sign.isPending ? 'Confirm in your wallet…' : 'Upload and sign'}
        </button>
        {!address && <p className="text-sm text-muted">Connect your wallet first.</p>}
      </div>
      <div aria-live="polite">
        {propose.isError && <ErrorState error={propose.error} />}
        {sign.isError && stillUnsigned && <ErrorState error={sign.error} />}
        {sign.isSuccess && (
          <p className="flex items-start gap-2 text-sm">
            <Icon name="check" className="h-5 w-5 shrink-0 text-original-fg" />
            <span className="min-w-0 break-words">Signed: “{sign.data.fileName}”. It is on its way to the chain.</span>
          </p>
        )}
      </div>
    </form>
  );
}

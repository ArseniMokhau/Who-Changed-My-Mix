// Registers every audio file in a folder as an original song (title = file name).
// The API answers right away; the songs reach the chain in batches afterwards.
// Usage: npm run register:folder -- <folder> [artist]
import { openAsBlob } from 'node:fs';
import { readdir } from 'node:fs/promises';
import path from 'node:path';

const AUDIO_EXTENSIONS = new Set(['.wav', '.mp3', '.flac', '.ogg', '.m4a']);
const apiUrl = process.env.API_URL ?? 'http://localhost:3000';
const [folder, artist] = process.argv.slice(2);

if (!folder) {
  console.error('Usage: npm run register:folder -- <folder> [artist]');
  process.exit(1);
}

const files = (await readdir(folder))
  .filter((name) => AUDIO_EXTENSIONS.has(path.extname(name).toLowerCase()))
  .sort();
if (files.length === 0) {
  console.error(`No audio files in ${folder}.`);
  process.exit(1);
}

let failed = 0;
for (const name of files) {
  const form = new FormData();
  form.append('file', await openAsBlob(path.join(folder, name)), name);
  form.append('title', path.parse(name).name);
  if (artist) {
    form.append('artist', artist);
  }

  const res = await fetch(`${apiUrl}/api/songs`, { method: 'POST', body: form });
  const body = await res.json();
  if (!res.ok) {
    failed++;
    console.error(`failed         ${name}: ${res.status} ${body.message}`);
    continue;
  }
  const outcome = res.status === 201 ? 'registered   ' : 'already known';
  console.log(`${outcome}  ${name}  ${body.id}  ${body.status}`);
}

console.log(
  `Done: ${files.length - failed} of ${files.length} accepted. Follow progress with GET ${apiUrl}/api/songs/<id>.`,
);
process.exitCode = failed === 0 ? 0 : 1;

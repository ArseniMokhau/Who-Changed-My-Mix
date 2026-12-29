// The project from the command line. The API has to run (API_URL, default http://localhost:3000).
//
//   npm run wcmm -- tracks
//   npm run wcmm -- history <track id>
//   npm run wcmm -- check <file>
//   npm run wcmm -- compare <version id> <version id or file> [--json]
//   npm run wcmm -- register <file> --track <id or new title> --type stem|mix|master|draft --author <name>
//                   [--change edit|mix|master|metadata|other] [--parent <version id>]... [--source <text>] [--description <text>]
//
// `register` signs as the author with the private key in WCMM_PRIVATE_KEY. The key never leaves this computer.
import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { setTimeout as wait } from 'node:timers/promises';
import { parseArgs } from 'node:util';
import { Wallet } from 'ethers';

const API_URL = process.env.API_URL ?? 'http://localhost:3000';
const POLL_MS = 1000;
const GIVE_UP_MS = 15 * 60 * 1000;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** A problem to show without a stack trace. */
class Problem extends Error {}

async function request(address, init) {
  const response = await fetch(`${API_URL}${address}`, init).catch(() => {
    throw new Problem(`Cannot reach the API at ${API_URL}. Is it running?`);
  });
  const text = await response.text();
  if (!response.ok) {
    let message = text;
    try {
      message = [JSON.parse(text).message].flat().join(' ');
    } catch {
      // not JSON: show it as it is
    }
    throw new Problem(`${response.status}: ${message}`);
  }
  return text;
}

const getJson = async (address) => JSON.parse(await request(address));
const sendJson = async (method, address, body) =>
  JSON.parse(
    await request(address, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
  );
const sendForm = async (address, form) =>
  JSON.parse(await request(address, { method: 'POST', body: form }));

async function readAudio(file) {
  if (!file || !existsSync(file)) {
    throw new Problem(`File not found: ${file ?? '(none given)'}`);
  }
  return readFile(file);
}

function formWith(file, data, fields = []) {
  const form = new FormData();
  form.append('file', new Blob([data]), path.basename(file));
  for (const [name, value] of fields) {
    if (value !== undefined) form.append(name, value);
  }
  return form;
}

const sha256 = (data) => '0x' + createHash('sha256').update(data).digest('hex');

async function tracks() {
  const { items } = await getJson('/api/tracks?limit=200');
  for (const track of items) {
    console.log(
      `${track.id}  ${track.title}${track.artist ? ` · ${track.artist}` : ''}`,
    );
  }
  if (items.length === 0) console.log('No tracks yet.');
}

async function history(id) {
  if (!UUID.test(id ?? ''))
    throw new Problem('Give the id of a track. See: tracks');
  const track = await getJson(`/api/tracks/${id}`);
  const names = new Map(track.versions.map((v) => [v.id, v.fileName]));
  console.log(`${track.title}: ${track.versions.length} version(s)`);
  for (const v of track.versions) {
    const parents = v.history.parentIds.map((parent) => names.get(parent));
    console.log(
      `\n${'  '.repeat(v.history.generation - 1)}${v.fileName}  (${v.artifactType}, ${v.changeType}, ${v.status})`,
    );
    const indent = '  '.repeat(v.history.generation);
    console.log(`${indent}id      ${v.id}`);
    console.log(`${indent}author  ${v.author.name} ${v.author.address}`);
    console.log(`${indent}date    ${v.createdAt}`);
    if (parents.length > 0)
      console.log(`${indent}from    ${parents.join(', ')}`);
  }
}

async function check(file) {
  const answer = await sendForm(
    '/api/integrity-checks',
    formWith(file, await readAudio(file)),
  );
  console.log(`${answer.fileName}: ${answer.match}`);
  for (const {
    version,
    track,
    history: place,
    chain,
    storage,
    record,
    changedFields,
  } of answer.matches) {
    console.log(
      `  ${track.title}, "${version.fileName}" by ${version.author.name} ${version.author.address}`,
    );
    console.log(
      `  registered ${version.registeredAt ?? 'not on the chain yet'}, chain ${chain}`,
    );
    console.log(
      `  step ${place.generation} of the history, ${place.isLatest ? 'the latest version' : 'a newer version exists'}`,
    );
    console.log(
      `  stored file ${storage.original}, sound ${storage.standard}, metadata ${storage.metadata}`,
    );
    console.log(
      `  database ${record}${changedFields.length > 0 ? `: ${changedFields.join(', ')} not as signed` : ''}`,
    );
  }
}

async function compare(originalId, suspect, { json }) {
  if (!UUID.test(originalId ?? '') || !suspect) {
    throw new Problem('Give a version id, and then a version id or a file.');
  }
  let comparison = UUID.test(suspect)
    ? await sendJson('POST', '/api/comparisons', {
        originalId,
        suspectId: suspect,
      })
    : await sendForm(
        '/api/comparisons',
        formWith(suspect, await readAudio(suspect), [
          ['originalId', originalId],
        ]),
      );
  const start = Date.now();
  while (
    comparison.status === 'PENDING' ||
    comparison.textStatus === 'WRITING'
  ) {
    if (Date.now() - start > GIVE_UP_MS)
      throw new Problem('No answer. Is the AI worker running?');
    await wait(POLL_MS);
    comparison = await getJson(`/api/comparisons/${comparison.id}`);
  }
  if (json) {
    console.log(JSON.stringify(comparison, null, 2));
    return;
  }
  if (comparison.status === 'FAILED') throw new Problem(comparison.error);
  console.log(
    `${comparison.original.fileName} -> ${comparison.suspect.fileName}\n`,
  );
  console.log(comparison.text.text);
  console.log('');
  for (const c of comparison.report.changes) {
    const amount = c.amount === null ? '' : `  ${c.amount}`;
    console.log(
      `  ${c.measured ? 'measured' : `${Math.round(100 * c.confidence)}%`}  ${c.scope}: ${c.type}${c.stem ? ` (${c.stem})` : ''}${amount}`,
    );
  }
}

async function register(file, options) {
  const data = await readAudio(file);
  const key = process.env.WCMM_PRIVATE_KEY;
  if (!key)
    throw new Problem('Set WCMM_PRIVATE_KEY to the private key of the author.');
  if (!options.track || !options.type || !options.author) {
    throw new Problem('--track, --type and --author are required.');
  }
  let author;
  try {
    author = new Wallet(key);
  } catch {
    throw new Problem('WCMM_PRIVATE_KEY is not a private key.');
  }
  const trackId = UUID.test(options.track)
    ? options.track
    : (await sendJson('POST', '/api/tracks', { title: options.track })).id;
  const parents = options.parent ?? [];
  const version = await sendForm(
    `/api/tracks/${trackId}/versions`,
    formWith(file, data, [
      ['artifactType', options.type],
      [
        'changeType',
        options.change ?? (parents.length > 0 ? 'other' : 'initial'),
      ],
      ['authorName', options.author],
      ['authorAddress', author.address],
      ['source', options.source],
      ['description', options.description],
      ...parents.map((id) => ['parentIds', id]),
    ]),
  );
  if (!version.signatureRequest)
    throw new Problem('No contract is deployed, so nothing can be signed.');

  // Never sign a hash only because a server sent it.
  const { domain, types, message } = version.signatureRequest;
  const metadata = await request(`/api/versions/${version.id}/metadata`);
  if (
    message.fileHash !== sha256(data) ||
    message.metadataHash !== sha256(metadata) ||
    JSON.parse(metadata).author?.address !== author.address
  ) {
    throw new Problem(
      'The server wants a signature for something else. Nothing was signed.',
    );
  }
  const signature = await author.signTypedData(domain, types, message);
  const signed = await sendJson(
    'PUT',
    `/api/versions/${version.id}/signature`,
    { signature },
  );
  console.log(
    `Registered as version ${signed.id} of track ${trackId}, signed by ${author.address}. Status: ${signed.status}.`,
  );
}

const text = { type: 'string' };
const COMMANDS = { tracks, history, check, compare, register };

try {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      json: { type: 'boolean' },
      track: text,
      type: text,
      change: text,
      author: text,
      source: text,
      description: text,
      parent: { type: 'string', multiple: true },
    },
  });
  const [name, ...rest] = positionals;
  const command = Object.hasOwn(COMMANDS, name ?? '') ? COMMANDS[name] : null;
  if (!command)
    throw new Problem(
      `Use one of: ${Object.keys(COMMANDS).join(', ')}. The first lines of scripts/wcmm.mjs explain them.`,
    );
  await (command === compare
    ? compare(rest[0], rest[1], values)
    : command(rest[0], values));
} catch (error) {
  const known =
    error instanceof Problem || error.code?.startsWith('ERR_PARSE_ARGS');
  console.error(known ? error.message : error);
  process.exitCode = 1;
}

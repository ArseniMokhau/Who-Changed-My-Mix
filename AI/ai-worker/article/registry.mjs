// B4: attacks on the registry, and how fast it is. Needs a fresh system (see article/README.md) and FFmpeg.
//
//   node article/registry.mjs prepare <folder with check histories>
//   node article/registry.mjs attacks
//   node article/registry.mjs speed
//
// prepare  registers 20 versions in five histories and remembers them in the system's temporary folder
// attacks  tries every attack 20 times and writes results/registry_attacks_after_fix.csv. The answers from before the
//          database was compared with the signed metadata are in results/registry_attacks.csv.
// speed    writes results/registry_speed.csv and results/registry_checks.csv
//
// The database and the storage are changed directly, as somebody with access to the server could do it.
// The keys are the public test keys of Hardhat and invented ones.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { setTimeout as wait } from 'node:timers/promises';

const root = new URL('../../../', import.meta.url);
const load = createRequire(new URL('API/main-api/package.json', root)); // the libraries of the API
const { Contract, HDNodeWallet, JsonRpcProvider, Mnemonic, NonceManager, Wallet, id: hashOf } = load('ethers');
const { Client } = load('pg');
const { DeleteObjectCommand, GetObjectCommand, PutObjectCommand, S3Client } = load('@aws-sdk/client-s3');

const API = process.env.API_URL ?? 'http://localhost:3000';
const CHAIN = process.env.RPC_URL ?? 'http://localhost:8545';
const BUCKET = 'versions';
const RESULTS = new URL('results/', import.meta.url);
const STATE = path.join(tmpdir(), 'wcmm-article-registry.json');
const CHAIN_OF_VERSIONS = ['v1', 'v2', 'v3', 'v4'];
const SONGS = 5;
const GROUPS = [1, 10, 50, 100];
const REPEATS = 5;
const POLL_MS = 500;
const GIVE_UP_MS = 10 * 60 * 1000;
const AUTHOR_NAME = 'Test author';
const REASONS = ['ZeroFileHash', 'UnknownParent', 'WrongSignature'];

const sha256 = (data) => '0x' + createHash('sha256').update(data).digest('hex');
const author = (i) => new Wallet(hashOf(`article author ${i}`));

async function call(method, address, body) {
  const form = body instanceof FormData;
  const response = await fetch(API + address, {
    method,
    body: form || body === undefined ? body : JSON.stringify(body),
    headers: form || body === undefined ? undefined : { 'Content-Type': 'application/json' },
  });
  const json = await response.json();
  return { status: response.status, json, text: [json.message ?? ''].flat().join(' ') };
}

async function need(answer) {
  const { status, json, text } = await answer;
  if (status >= 300) throw new Error(`${status}: ${text}`);
  return json;
}

function upload(name, data, fields = {}) {
  const form = new FormData();
  form.append('file', new Blob([data]), name);
  for (const [key, value] of Object.entries(fields)) form.append(key, value);
  return form;
}

const propose = (trackId, name, data, wallet, fields = {}) =>
  call('POST', `/api/tracks/${trackId}/versions`, upload(name, data, {
    artifactType: 'mix', changeType: fields.parentIds ? 'other' : 'initial', authorName: AUTHOR_NAME,
    authorAddress: wallet.address, description: 'as registered', ...fields }));

const signed = ({ signatureRequest: r }, wallet) => wallet.signTypedData(r.domain, r.types, r.message);
const send = (version, signature) => call('PUT', `/api/versions/${version.id}/signature`, { signature });
const check = (name, data) => need(call('POST', '/api/integrity-checks', upload(name, data)));
const newTrack = async (title) => (await need(call('POST', '/api/tracks', { title }))).id;

/** Asks until every version of the track is confirmed. Gives the moment at which each was first seen confirmed. */
async function confirmed(trackId, ids) {
  const seen = new Map();
  const start = Date.now();
  while (seen.size < ids.length) {
    if (Date.now() - start > GIVE_UP_MS) throw new Error(`Only ${seen.size} of ${ids.length} versions were confirmed.`);
    const { versions } = await need(call('GET', `/api/tracks/${trackId}`));
    for (const v of versions) {
      if (v.status === 'FAILED') throw new Error(`${v.id} failed: ${v.lastError}`);
      if (v.status === 'CONFIRMED' && ids.includes(v.id) && !seen.has(v.id)) seen.set(v.id, Date.now());
    }
    if (seen.size < ids.length) await wait(POLL_MS);
  }
  return ids.map((id) => seen.get(id));
}

/** A WAV file with other tags, a FLAC as WAV, or an MP3. */
function convert(input, ending, ...options) {
  const out = path.join(tmpdir(), `wcmm-article-${process.pid}.${ending}`);
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', input, ...options, out]);
  const data = readFileSync(out);
  rmSync(out);
  return data;
}

const asWav = (file) => convert(file, 'wav', '-c:a', 'pcm_s24le');

function writeCsv(name, rows) {
  const cell = (v) => (/[",\n]/.test(String(v)) ? `"${String(v).replaceAll('"', '""')}"` : String(v));
  const lines = [Object.keys(rows[0]), ...rows.map((r) => Object.values(r))].map((r) => r.map(cell).join(','));
  writeFileSync(new URL(name, RESULTS), lines.join('\n') + '\n');
}

function readState() {
  if (!existsSync(STATE)) throw new Error('Run "prepare" first.');
  const state = JSON.parse(readFileSync(STATE, 'utf8'));
  for (const v of state.versions) v.data = asWav(v.file);
  return state;
}

async function prepare(folder) {
  const versions = [];
  const songs = readdirSync(folder).sort().slice(0, SONGS);
  for (const [i, song] of songs.entries()) {
    const trackId = await newTrack(`History ${i + 1}`);
    let parent = null;
    for (const name of CHAIN_OF_VERSIONS) {
      const file = path.join(folder, song, `${name}.flac`);
      const version = await need(propose(trackId, `${name}.wav`, asWav(file), author(i), parent ? { parentIds: parent.id } : {}));
      await need(send(version, await signed(version, author(i))));
      parent = version;
      versions.push({ ...version, author: i, file, signatureRequest: undefined, message: version.signatureRequest.message });
    }
  }
  for (const trackId of new Set(versions.map((v) => v.trackId))) {
    await confirmed(trackId, versions.filter((v) => v.trackId === trackId).map((v) => v.id));
  }
  writeFileSync(STATE, JSON.stringify({ folder, versions }));
  console.log(versions.length, 'versions are registered');
}

async function attacks() {
  const { versions } = readState();
  const db = new Client({ host: 'localhost', port: 5432, user: 'admin', password: 'password', database: 'whocangedmymix' });
  await db.connect();
  const s3 = new S3Client({
    endpoint: 'http://localhost:8333', region: 'us-east-1', forcePathStyle: true,
    credentials: { accessKeyId: 'wcmm', secretAccessKey: 'wcmm-local-secret' },
    requestChecksumCalculation: 'WHEN_REQUIRED', responseChecksumValidation: 'WHEN_REQUIRED',
  });
  const read = async (Key) => Buffer.concat(await (await s3.send(new GetObjectCommand({ Bucket: BUCKET, Key }))).Body.toArray());
  const write = (Key, Body) => s3.send(new PutObjectCommand({ Bucket: BUCKET, Key, Body }));
  const rows = [];
  const add = (attack, n, version, expected, answer, found) =>
    rows.push({ attack, try: n + 1, version: `${versions[n].fileName} of history ${versions[n].author + 1}`, expected, answer, found });

  /** The answer of an integrity check about one version, in short. */
  const examine = async (v) => {
    const { match, matches } = await check(v.fileName, v.data);
    const m = matches.find(({ version }) => version.id === v.id);
    return m ? { match, chain: m.chain, ...m.storage, record: m.record, fields: m.changedFields.join(' ') || 'none' } : { match };
  };
  const short = (a) => Object.entries(a).map(([k, value]) => `${k} ${value}`).join(', ');
  const untouched = { match: 'EXACT_FILE', chain: 'REGISTERED', original: 'VALID', standard: 'VALID', metadata: 'VALID',
    record: 'VALID', fields: 'none' };
  const intact = async (v) => {
    if (short(await examine(v)) !== short(untouched)) throw new Error(`${v.fileName} is not as registered.`);
  };
  /** Changes something, asks, and puts it back. */
  async function tamper(attack, expected, field, change, restore) {
    for (const [n, v] of versions.entries()) {
      await change(v, n);
      const answer = await examine(v);
      await restore(v, n);
      await intact(v);
      add(attack, n, v, expected, short(answer), answer[field] !== untouched[field]);
    }
    console.log(attack);
  }
  const set = (column, value, v) => db.query(`UPDATE versions SET "${column}" = $1 WHERE id = $2`, [value, v.id]);
  const registeredValue = (v, column) =>
    ({ authorAddress: author(v.author).address, authorName: AUTHOR_NAME, originalFileName: v.fileName })[column] ?? v[column];
  const inDb = (attack, expected, field, column, value) =>
    tamper(attack, expected, field, (v, n) => set(column, value(v, n), v), (v) => set(column, registeredValue(v, column), v));
  for (const v of versions) await intact(v);

  await inDb('author changed in the database', 'chain CHAIN_MISMATCH', 'chain', 'authorAddress', (v, n) => author(`stranger ${n}`).address);
  await inDb('parents changed in the database', 'chain CHAIN_MISMATCH', 'chain', 'parentHashes',
    (v, n) => (v.parentHashes.length === 0 ? [sha256(`invented ${n}`)] : []));
  await inDb('description changed in the database', 'record CHANGED', 'record', 'description', () => 'something else');

  const metadataKey = (v) => `metadata/${v.metadataHash.slice(2)}.json`;
  const originalKey = (v) => `originals/${v.fileHash.slice(2)}`;
  const kept = new Map();
  for (const v of versions) kept.set(v.id, await read(metadataKey(v)));
  await tamper('description changed in the stored metadata', 'metadata CHANGED', 'metadata',
    (v) => write(metadataKey(v), kept.get(v.id).toString().replace('as registered', 'something else')),
    (v) => write(metadataKey(v), kept.get(v.id)));
  await tamper('file replaced in the storage', 'original CHANGED', 'original',
    (v, n) => write(originalKey(v), versions[(n + 1) % versions.length].data), (v) => write(originalKey(v), v.data));
  await tamper('file deleted from the storage', 'original MISSING', 'original',
    (v) => s3.send(new DeleteObjectCommand({ Bucket: BUCKET, Key: originalKey(v) })), (v) => write(originalKey(v), v.data));

  // new versions: the registered ones with other tags, so that the files are new
  const retagged = versions.map((v, n) => convert(v.file, 'wav', '-c:a', 'pcm_s24le', '-metadata', `title=attack ${n}`));
  const status = ({ status: code, text }) => `${code} ${text}`.trim();
  const forged = [];
  const orphans = [];
  for (const [n, v] of versions.entries()) {
    const wallet = author(v.author);
    const [other] = versions.filter((o) => o.trackId === v.trackId && o.id !== v.id);
    const first = await need(propose(v.trackId, 'new.wav', retagged[n], wallet, { parentIds: v.id }));
    let answer = await send(first, await signed(first, author(`stranger ${n}`)));
    add('signature of another key', n, v, '400', status(answer), answer.status === 400);

    const old = await signed(first, wallet); // for the parent v
    const second = await need(propose(v.trackId, 'new.wav', retagged[n], wallet, { parentIds: other.id }));
    answer = await send(second, old);
    add('old signature for other parents', n, v, '400', status(answer), answer.status === 400);
    forged.push([{ ...first.signatureRequest.message, parents: [other.fileHash] }, old]);

    answer = await propose(v.trackId, 'new.wav', retagged[n], wallet, { parentIds: crypto.randomUUID() });
    add('unknown parent', n, v, '400', status(answer), answer.status === 400);
    const orphan = { ...first.signatureRequest, message: { ...first.signatureRequest.message, parents: [sha256(`nowhere ${n}`)] } };
    orphans.push([orphan.message, await signed({ signatureRequest: orphan }, wallet)]);

    answer = await propose(v.trackId, v.fileName, v.data, author(`second ${n}`));
    add('same file by a second author', n, v, '400', status(answer), answer.status === 400);

    const tags = await check('tags.wav', retagged[n]);
    add('only the tags changed', n, v, 'SAME_AUDIO', tags.match, tags.match === 'SAME_AUDIO' && tags.matches.some((m) => m.version.id === v.id));
    const mp3 = await check('again.mp3', convert(v.file, 'mp3', '-b:a', '320k'));
    add('saved again as MP3', n, v, 'NONE (known limit)', mp3.match, mp3.match !== 'NONE');
    // a real signature for the last attack
    v.valid = [first.signatureRequest.message, old];
  }

  const { address, abi } = JSON.parse(readFileSync(new URL('BLOCKCHAIN/deployments/localhost.json', root), 'utf8'));
  const provider = new JsonRpcProvider(CHAIN, undefined, { cacheTimeout: -1 });
  const mnemonic = Mnemonic.fromPhrase('test test test test test test test test test test test junk');
  const account = (i) => new NonceManager(HDNodeWallet.fromMnemonic(mnemonic, `m/44'/60'/0'/0/${i}`).connect(provider));
  const contract = (i) => new Contract(address, abi, account(i));
  const registered = async (hash) => (await contract(0).getVersion(hash)).registeredAt !== 0n;

  /** Account 0 is the registrar, so the contract is the only thing that can still say no. */
  async function dishonest(attack, expected, list) {
    const tx = await contract(0).registerVersions(list.map(([m]) => m), list.map(([, s]) => s), { gasLimit: 15_000_000 });
    const receipt = await tx.wait();
    const events = receipt.logs.map((log) => contract(0).interface.parseLog(log));
    for (const [n, [message]] of list.entries()) {
      const event = events.find((e) => e.args.fileHash === message.fileHash);
      const reason = event.name === 'VersionRejected' ? REASONS[Number(event.args.reason)] : event.name;
      add(attack, n, versions[n], expected, reason, reason === expected && !(await registered(message.fileHash)));
    }
    console.log(attack);
  }
  await dishonest('old signature for other parents, by a dishonest registrar', 'WrongSignature', forged);
  await dishonest('unknown parent, by a dishonest registrar', 'UnknownParent', orphans);

  // the other texts of the database, added when the description turned out not to be compared
  for (const [name, column, value] of [
    ['author name', 'authorName', 'Somebody else'], ['file name', 'originalFileName', 'other.wav'],
    ['source', 'source', 'another program'], ['kind', 'artifactType', 'stem'], ['type of change', 'changeType', 'metadata'],
  ]) {
    await inDb(`${name} changed in the database`, 'record CHANGED', 'record', column, () => value);
  }

  const sent = [];
  for (const [n, v] of versions.entries()) {
    const caller = contract(1 + (n % 19));
    const args = [[v.valid[0]], [v.valid[1]]];
    const reason = await caller.registerVersions.staticCall(...args).then(() => 'accepted', (error) => error.revert?.name ?? error.code);
    sent.push([v, reason, await caller.registerVersions(...args, { gasLimit: 1_000_000 })]);
  }
  for (const [n, [v, reason, tx]] of sent.entries()) {
    const failed = await tx.wait().then(() => false, (error) => error.receipt?.status === 0);
    const answer = `${reason}, transaction ${failed ? 'failed' : 'went through'}`;
    add('caller is not the registrar', n, v, 'NotRegistrar', answer, reason === 'NotRegistrar' && failed && !(await registered(v.valid[0].fileHash)));
  }
  for (const v of versions) await intact(v);
  await db.end();
  provider.destroy();
  writeCsv('registry_attacks_after_fix.csv', rows);
  for (const attack of new Set(rows.map((r) => r.attack))) {
    const here = rows.filter((r) => r.attack === attack);
    console.log(`${attack}: ${here.filter((r) => r.found).length} of ${here.length} found; ${[...new Set(here.map((r) => r.answer.slice(0, 90)))].slice(0, 2).join(' | ')}`);
  }
}

const middle = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.ceil((sorted.length - 1) / 2)]) / 2;
};

/** 0 to 1, always the same for the same name. */
const draw = (name) => Number(BigInt(hashOf(name)) % 1_000_000n) / 1_000_000;

async function speed() {
  const { folder, versions } = readState();
  const checks = [];
  for (const v of versions) {
    const start = performance.now();
    await check(v.fileName, v.data);
    checks.push({ version: v.fileName, history: v.author + 1, megabytes: (v.data.length / 1e6).toFixed(1), seconds: ((performance.now() - start) / 1000).toFixed(3) });
  }
  writeCsv('registry_checks.csv', checks);
  console.log('one integrity check, median seconds:', middle(checks.map((c) => Number(c.seconds))));

  // one short sound per version, all different
  const sound = asWav(path.join(folder, readdirSync(folder).sort()[0], 'v3.flac')).subarray(0, 44 + 3 * 44100);
  const rows = [];
  for (let repeat = 1; repeat <= REPEATS; repeat++) {
    for (const count of GROUPS) {
      const trackId = await newTrack(`Speed ${count}, ${repeat}`);
      const waiting = [];
      for (let i = 0; i < count; i++) {
        const data = Buffer.concat([sound, createHash('sha256').update(`${repeat} ${count} ${i}`).digest(), Buffer.alloc(1)]);
        const version = await need(propose(trackId, `${i}.wav`, wavWithRightLength(data), author(i % 5)));
        waiting.push([version, await signed(version, author(i % 5))]);
      }
      await wait(12_000 * draw(`${repeat} ${count}`)); // blocks come every 12 s
      const sent = Date.now();
      const asking = confirmed(trackId, waiting.map(([v]) => v.id));
      await Promise.all(waiting.map(([v, signature]) => need(send(v, signature))));
      const accepted = Date.now();
      const seconds = (await asking).map((moment) => (moment - sent) / 1000);
      const { versions: done } = await need(call('GET', `/api/tracks/${trackId}`));
      rows.push({ versions: count, repeat, median_seconds: middle(seconds).toFixed(1), last_seconds: Math.max(...seconds).toFixed(1),
        signatures_accepted_seconds: ((accepted - sent) / 1000).toFixed(2), transactions: new Set(done.map((v) => v.txHash)).size });
      console.log(rows.at(-1));
    }
  }
  writeCsv('registry_speed.csv', rows);
}

/** The two length fields of a WAV file, for a sound that was cut. */
function wavWithRightLength(data) {
  const at = data.indexOf('data');
  data.writeUInt32LE(data.length - 8, 4);
  data.writeUInt32LE(data.length - at - 8, at + 4);
  return data;
}

const [step, folder] = process.argv.slice(2);
if (step === 'prepare' && folder) await prepare(folder);
else if (step === 'attacks') await attacks();
else if (step === 'speed') await speed();
else console.error('Use: prepare <folder>, attacks or speed. The first lines of this file explain them.');

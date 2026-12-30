# Changes and additions, 20–29 November 2026

This document lists every change made to *Who changed my mix?* between 20 and 29 November 2026, starting from commit `ac6bc9f` ("First AI training attempts"). It covers the code, the database, the API, configuration, dependencies, tests, documentation, and the changes made on the development machine outside the repository.

Everything was committed by Azami as Conventional Commits on one branch per milestone. Commits up to `1d10122` (milestones 1–5) are merged into `main` (pull request #2). Milestones 6 and 7 are on their own branches and not merged yet.

## Contents

1. [Overview by milestone](#overview-by-milestone)
2. [Milestone details](#milestone-details)
3. [API endpoints](#api-endpoints)
4. [Database changes](#database-changes)
5. [Configuration](#configuration)
6. [New dependencies](#new-dependencies)
7. [Tests](#tests)
8. [Bugs found and fixed along the way](#bugs-found-and-fixed-along-the-way)
9. [Changes outside the repository](#changes-outside-the-repository)
10. [Open items](#open-items)
11. [All commits](#all-commits)
12. [Milestone 8: model v2 (22–23 December 2026)](#milestone-8-model-v2-2223-december-2026)

---

## Overview by milestone

| # | Milestone | Branch | Commits | State |
|---|---|---|---|---|
| 1 | Local blockchain with the `AudioRegistry` contract | `feat/blockchain-contracts` | 3 | merged |
| 2 | API connected to the blockchain, and the blockchain PDF | `feat/api-blockchain` | 6 | merged |
| 3 | AI failures reported instead of staying pending | `fix/ai-failure-webhook` | 4 | merged |
| 4 | First dashboard and its read endpoints | `feat/frontend-dashboard` | 7 | merged |
| 5 | README in Polish with an English copy | `docs/readme-update` | 1 | merged (#2) |
| 6 | Dashboard rebuilt as design B, "Verdict First" | `feat/dashboard-verdict-first` | 6 | not merged |
| 7 | The whole project with one Docker command | `feat/docker-compose` | see [milestone 7](#7-the-whole-project-with-one-docker-command) | not merged |

---

## Milestone details

### 1. Local blockchain with the `AudioRegistry` contract

A Hardhat 3 project in `BLOCKCHAIN/` with one Solidity contract that stores the SHA-256 hash of each original song.

**Added**
- `BLOCKCHAIN/contracts/AudioRegistry.sol`: `registerBatch(bytes32[])` (registrar only; skips hashes that are already registered, so a batch can be sent again safely), `isRegistered`, `getRecord`, and the `SongRegistered` event.
- `BLOCKCHAIN/hardhat.config.ts`: three networks. `default` mines instantly for tests, `localchain` mines one block every `BLOCK_TIME` seconds (default 12, like Ethereum), and `localhost` connects to a running node.
- `BLOCKCHAIN/scripts/deploy.ts`: deploys the contract and writes `deployments/localhost.json` (address, chain id, registrar, deploy block, ABI), so no backend hard-codes the address.
- `BLOCKCHAIN/test/AudioRegistry.ts`: 7 contract tests.
- `BLOCKCHAIN/Dockerfile`, `.dockerignore`, `.gitignore`, `package.json`, `package-lock.json`, `tsconfig.json`, `README.md`.

**Changed**
- `API/docker-compose.yml`: new services `blockchain` (the node, with a health check) and `blockchain-deploy` (a one-off job that deploys and writes the deployment file to the host).
- `README.md`: how to run the chain.

### 2. API connected to the blockchain, and the blockchain PDF

**Added**
- `API/main-api/src/blockchain/`: `blockchain.config.ts` (settings from environment variables), `blockchain.service.ts` (the only code that talks to the chain, through ethers), `blockchain.module.ts`, `file-hash.ts` (SHA-256 of the upload as a `bytes32`).
- `API/main-api/src/songs/`: the `songs` table (`song.entity.ts`), registration (`songs.service.ts`, `songs.controller.ts`), the background batcher (`song-registration.service.ts`, `song-registration.processor.ts`) and its rules as pure functions (`registration-rules.ts`).
- `API/main-api/scripts/register-songs.mjs` and the npm script `register:folder`: registers every audio file in a folder.
- `docs/blockchain.pdf`: a 16-page walkthrough of the contract, the local chain and the backend code, with measured gas costs.

**Changed**
- `audio/*`: `/audio/verify` hashes the upload and stores the blockchain match on `audio_metadata`.
- `app.module.ts`: imports the songs module.
- `README.md`, `BLOCKCHAIN/README.md`: registration, settings and a link to the PDF.

**How registration works:** the song is saved as `PENDING`. Every 5 seconds a Bull job sends all waiting songs in one `registerBatch` transaction (`SUBMITTED`) and marks them `CONFIRMED` after 2 confirmations. Stuck or reverted transactions are retried up to 3 times, then marked `FAILED`.

### 3. AI failures reported instead of staying pending

Before, the worker only called the webhook on success. A missing model, an undecodable file or any other error left the upload `PENDING` forever.

**Added**
- `AI/ai-worker/webhook.py`: builds the webhook payload for success and for failure.
- `AI/ai-worker/tests/test_webhook.py`, `AI/ai-worker/requirements-dev.txt` (pytest, ruff).
- `API/main-api/src/audio/ai-result.ts`: turns the webhook body into the stored fields.

**Changed**
- `AI/ai-worker/main.py`: always calls the webhook.
- `audio_metadata` gets `aiError`; the status becomes `failed` with the reason.
- `FRONTEND/frontend/app/page.tsx`: the old page stopped polling on `failed`.

### 4. First dashboard and its read endpoints

**Added (API)**
- `GET /api/blockchain` (`blockchain.controller.ts`, `BlockchainService.getStatus`).
- `GET /api/songs` with counts per status (`song-counts.ts`).
- `POST /api/verifications`, `GET /api/verifications` and `GET /api/verifications/:id` (`verifications.controller.ts`, `verification.dto.ts`).
- `common/limit.ts`: checks the `?limit=` value.

**Added (frontend)**
- The app moved from `app/` to `src/app/`. All `fetch` calls are in `src/api/`, with TanStack Query hooks in `src/api/hooks.ts`.
- A first dashboard: chain status, totals, verify and register panels, two tables. Light and dark themes.
- Vitest tests for `src/lib/format.ts` and `src/api/client.ts`.

**Fixed:** `audio_metadata.createdAt` was a timestamp without time zone, so every verification looked an hour old (see [bugs](#bugs-found-and-fixed-along-the-way)).

### 5. README in Polish with an English copy

As `CLAUDE.md` requires, `README.md` is now in Polish and `README.en.md` holds the same content in English. Both were rewritten to match the code. Claims the code did not back up were removed: detection of AI voice cloning, an API `.env` file, the `audio_vips` database name and a worker `requirements.txt`.

### 6. Dashboard rebuilt as design B, "Verdict First"

The design is in `docs/design-b-verdict-first.png`.

**Worker**
- `AI/ai-worker/analysis_result.py` (new): turns the per-segment probabilities into the score, the `label` (the more likely edit, or `original`) and one entry per segment. It also computes `modelVersion` (weights file name and when it was written).
- `ai_engine.py`, `webhook.py`: the webhook now also sends `segments`, `label` and `modelVersion`.

**API**
- The webhook body is validated (`parseAiResultBody`); a 400 lists every problem.
- `audio_metadata` stores `segments` (jsonb), `label`, `modelVersion` and `updatedAt`.
- `GET /api/verifications/:id` returns them. For a registered file it adds `blockchain.proof` (block, confirmations, transaction, registrar, registration time). While the AI is pending the response has `Retry-After: 2`.
- The batcher stores the mining block as soon as a batch is mined and the registrant when it confirms. Song responses add `confirmations`, `requiredConfirmations` and `registrant`.

**Frontend** (replaces the components of milestone 4)
- New components: `Dashboard`, `Hero` (tab toggle), `DropZone`, `RegisterForm`, `ResultCard`, `SegmentChart`, `StatsRow`, `RecentChecks`, `LatestRegistration`, `icons`.
- New logic in `src/lib/`: `headline.ts` (the one-sentence verdict), `result.ts` (step tiles, summary, explanations), `segments.ts` (the per-segment verdict), `registration.ts` (the stepper), `use-stored-value.ts` (remembers the latest registration in `localStorage`).
- Accessibility rules: every state has an icon and text, never colour alone. Blue means original, orange modified, red only errors. Text contrast is at least 5.6:1 in both themes, and touch targets are at least 44 px.
- `vitest.config.mts`: the `@/` path alias for tests.

### 7. The whole project with one Docker command

`docker compose up -d --build` in the repository root builds and starts everything: PostgreSQL, Redis, the local chain and its deploy job, the API, the AI worker and the dashboard.

**Added**
- `docker-compose.yml` (root): includes `API/docker-compose.yml` and adds `api`, `ai-worker` and `frontend`. The API and the worker share an `uploads` volume, because the worker reads files by the path the API stored. The worker gets the trained weights from `AI/ai-worker/weights`, mounted read-only.
- `API/main-api/Dockerfile`, `AI/ai-worker/Dockerfile`, `FRONTEND/frontend/Dockerfile`, each with a `.dockerignore`.
- `AI/ai-worker/requirements.txt`: the worker's packages, pinned to the developed versions. The image installs the CPU-only PyTorch build.
- `API/main-api/src/config/connections.ts`: database and Redis settings from environment variables, with the previous values as defaults.
- `AI/ai-worker/settings.py`: Redis host and port and the API address from environment variables.

**Changed**
- `API/main-api/src/app.module.ts`: uses `connections.ts` instead of fixed `localhost` values.
- `AI/ai-worker/main.py`: uses `settings.py` instead of fixed `localhost` values.
- `API/docker-compose.yml`: health checks for PostgreSQL and Redis, so the API starts only when they are ready.

The console setup still works unchanged: every new setting defaults to the old value.

**Checked on 29 November 2026:** `docker compose up -d --build` built and started all 7 services (exit code 0). A song registered through the containerised API was confirmed after 28 seconds. Verifying the same file returned `REGISTERED` with a proof, and the worker container analysed the upload from the shared volume with the mounted weights (5 segments, label `pitch_shift`). The dashboard container loaded its data in a browser.

---

## API endpoints

| Endpoint | Milestone | What it does |
|---|---|---|
| `POST /api/songs` | 2 | Registers an original (multipart `file`, `title`, optional `artist`). 201 with `Location`, or 200 if the same file was registered before. |
| `GET /api/songs/:id` | 2, extended in 6 | One song with its status, `blockNumber`, `confirmations`, `requiredConfirmations`, `registeredAt`, `registrant`. |
| `GET /api/songs` | 4 | Newest songs (`?limit`, default 50, max 200) and counts per status. |
| `POST /api/verifications` | 4 | Checks a file against the chain and queues the AI. 201 with `Location`. |
| `GET /api/verifications` | 4 | Newest verifications (`?limit`, default 20, max 100), `total` and `manipulated`. |
| `GET /api/verifications/:id` | 4, extended in 6 | One verification with the blockchain match, the matched song, `proof`, `updatedAt` and the AI result with `label`, `segments`, `modelVersion`. `Retry-After: 2` while pending. |
| `GET /api/blockchain` | 4 | Whether the chain answers, the current block and whether the contract is deployed. |
| `POST /audio/verify` | changed in 2 | Also returns `blockchain.fileHash`, `match` and `matchedSongId`. |
| `POST /audio/webhook/ai-result` | changed in 3 and 6 | Accepts `failed` with `error`, and `segments`, `label`, `modelVersion`. Validated since milestone 6. |

## Database changes

TypeORM creates and changes the tables itself (`synchronize: true`).

| Table | Column(s) | Milestone |
|---|---|---|
| `songs` (new) | `id`, `title`, `artist`, `originalFileName`, `fileHash` (unique), `status`, `attempts`, `txHash`, `submittedAt`, `blockNumber`, `registeredAt`, `lastError`, `createdAt` | 2 |
| `songs` | `registrant` | 6 |
| `audio_metadata` | `blockchainMatch`, `matchedSongId` (`blockchainHash` existed but was never filled before) | 2 |
| `audio_metadata` | `aiError` | 3 |
| `audio_metadata` | `createdAt` changed to `timestamptz` | 4 |
| `audio_metadata` | `segments` (jsonb), `label`, `modelVersion`, `updatedAt` | 6 |

On an existing database the `createdAt` type change re-creates the column and resets old upload times. To keep them, run this before starting the new API:

```sql
ALTER TABLE audio_metadata ALTER COLUMN "createdAt" TYPE timestamptz USING "createdAt" AT TIME ZONE 'UTC';
```

## Configuration

All new settings are optional; the defaults fit a local console setup.

| Variable | Used by | Default | Milestone |
|---|---|---|---|
| `BLOCK_TIME` | chain | `12` | 1 |
| `RPC_URL`, `REGISTRAR_ADDRESS`, `DEPLOYMENT_FILE` | deploy script | `http://127.0.0.1:8545`, account #0, `deployments/localhost.json` | 1 |
| `BLOCKCHAIN_RPC_URL`, `BLOCKCHAIN_DEPLOYMENT_FILE`, `BLOCKCHAIN_PRIVATE_KEY` | API | local node, `../../BLOCKCHAIN/deployments/localhost.json`, Hardhat account #0 on chain 31337 only | 2 |
| `BLOCKCHAIN_CONFIRMATIONS`, `BLOCKCHAIN_BATCH_INTERVAL_MS`, `BLOCKCHAIN_BATCH_SIZE`, `BLOCKCHAIN_SUBMIT_TIMEOUT_MS`, `BLOCKCHAIN_MAX_ATTEMPTS`, `BLOCKCHAIN_READ_TIMEOUT_MS` | API | `2`, `5000`, `100`, `120000`, `3`, `3000` | 2 |
| `NEXT_PUBLIC_API_URL` | dashboard | `http://localhost:3000` | 4 |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `REDIS_HOST`, `REDIS_PORT` | API | `localhost`, `5432`, `admin`, `password`, `whocangedmymix`, `localhost`, `6379` | 7 |
| `REDIS_HOST`, `REDIS_PORT`, `API_URL` | AI worker | `localhost`, `6379`, `http://localhost:3000` | 7 |

## New dependencies

| Package | Where | Why |
|---|---|---|
| `hardhat` 3 with `@nomicfoundation/hardhat-ethers`, `-mocha`, `-ethers-chai-matchers`, `ethers`, `chai`, `mocha`, `typescript` | `BLOCKCHAIN` (dev) | Compile, test and run the local chain. Only the plugins that are used, not the full toolbox. |
| `ethers` 6 | API | Sign transactions and read the contract. |
| `@tanstack/react-query` 5 | frontend | Server data and polling, required by `CLAUDE.md`. |
| `vitest` 4 | frontend (dev) | Frontend unit tests. Version 4 because version 5 needs newer Node types than the project uses. |
| `pytest`, `ruff` | worker (dev, `requirements-dev.txt`) | Tests and lint, required by `CLAUDE.md`. |

The worker's runtime packages were already used but never listed; milestone 7 lists them in `requirements.txt`.

## Tests

| Part | Before | Now | What the new tests cover |
|---|---|---|---|
| Blockchain | 0 | 7 | The contract: batches, events, skipping registered hashes, rejected callers and inputs. |
| API | 0 | 58 | File hash, registration rules, the batcher, song counts, limits, verification and song responses, webhook validation, `Retry-After`, chain status, connection settings. |
| AI worker | 0 | 11 | Webhook payload, segment summary and label, model version, settings. |
| Frontend | 0 | 79 | The headline for every blockchain × AI combination, the segment chart (bars, legend, empty state), step tiles, summary, explanations, the stepper, formatting, the API error message. |

## Bugs found and fixed along the way

| Bug | Found in | Fix |
|---|---|---|
| On a fresh chain the API could send a batch before the contract existed. It used the deployer's nonce, so the contract was deployed at a different address, and the API kept writing to an empty one. | milestone 2, end-to-end test | The API sends only when the contract address has code, and reloads the deployment file when it changes. |
| A failed AI analysis left the upload `PENDING` forever. | milestone 3 | The worker always reports, and the API stores `failed` with the reason. |
| `audio_metadata.createdAt` was read back one hour off (timestamp without time zone, read as local time). | milestone 4, browser test | Column changed to `timestamptz`. |
| The "Title" label of the register form pointed at a heading with the same `id`. | milestone 4, browser test | Card headings got their own ids. |
| The segment chart could contradict the verdict: a file flagged as pitch-shifted showed only blue bars and "0 of 4 segments". | milestone 6, browser test | Segments use the same rule as the file: edited when 1 − P(original) > 0.50. |
| At 360 px the page was 425 px wide, because a one-column grid grew to the longest file name. | milestone 6, browser test | Explicit `grid-cols-1` (minmax(0, 1fr)). |

## Changes outside the repository

These were made on the development machine while working and are not part of any commit:

- **Docker Desktop** was started several times to run PostgreSQL, Redis and the chain. Containers of the old project name `api` were stopped (not removed) before the full-stack test in milestone 7.
- **Local database:** `audio_metadata.createdAt` was converted in place with the SQL shown under [database changes](#database-changes), so existing upload times were kept. Test songs and test verifications from the end-to-end runs are in this database.
- **Python:** `pytest` and `ruff` were installed into `AI/ai-worker/.venv`.
- **Node:** `FRONTEND/frontend/node_modules` was deleted and reinstalled after npm 10.5 hit an internal error. `vitest` was installed with npm 11 through `npx`; the global npm is unchanged.
- **Generated files:** `BLOCKCHAIN/deployments/localhost.json` is rewritten on every deploy (not committed). `FRONTEND/frontend/next-env.d.ts` is rewritten by Next.js and was left out of the commits.

## Open items

- `docs/blockchain.pdf` describes the state of milestone 2; it does not cover the endpoints and fields added later.
- `CLAUDE.md` is not tracked in Git, although both READMEs link to it.
- The local chain lives in memory: after a restart, earlier songs show `CHAIN_MISMATCH` until they are registered again.
- Errors use NestJS's default JSON, not ProblemDetails; planned with the C# backend.
- `AI/ai-worker/main.py` has 5 ruff findings that were there before this work.
- The mockup's "closest registered song by title", per-step timings and track length are not shown, because the API has no data for them.
- `FRONTEND/frontend/AGENTS.md` and `FRONTEND/frontend/CLAUDE.md` are deleted in the working tree. That deletion was there before this work and is not committed.

## All commits

| Commit | Date | Message |
|---|---|---|
| `f0b30ea` | 2026-11-20 | feat(blockchain): add AudioRegistry contract, tests and deploy script |
| `4b64f5f` | 2026-11-20 | build(blockchain): run local chain and deploy job in Docker |
| `c69e002` | 2026-11-20 | docs(blockchain): document running the local chain |
| `6cd6830` | 2026-11-20 | feat(api): add blockchain client for the AudioRegistry contract |
| `ae42e88` | 2026-11-20 | feat(api): register songs on the chain in background batches |
| `8b8cf85` | 2026-11-20 | feat(api): report blockchain match when verifying audio |
| `7e20892` | 2026-11-20 | feat(api): add script to register a folder of songs |
| `93660c2` | 2026-11-20 | docs: document song registration and blockchain settings |
| `ea24df4` | 2026-11-20 | docs: add blockchain module walkthrough (PDF) |
| `21a91e9` | 2026-11-22 | fix(api): store failed AI analyses with their reason |
| `fc86800` | 2026-11-22 | fix(worker): report failed analyses to the API |
| `45a1af8` | 2026-11-22 | fix(frontend): stop polling when the AI analysis failed |
| `d47e0a4` | 2026-11-22 | docs: describe AI failure reporting and worker tests |
| `99efd78` | 2026-11-22 | feat(api): add GET /api/blockchain with chain status |
| `6f556e7` | 2026-11-22 | feat(api): list songs with counts per status |
| `33af153` | 2026-11-22 | feat(api): add /api/verifications endpoints |
| `a39d457` | 2026-11-22 | fix(api): store verification times with time zone |
| `c1c4ecb` | 2026-11-22 | feat(frontend): add typed API client and display helpers |
| `1a40003` | 2026-11-22 | feat(frontend): replace upload page with a dashboard |
| `793efb3` | 2026-11-22 | docs: describe the dashboard and the new API endpoints |
| `1d10122` | 2026-11-27 | docs: rewrite README in Polish with an English copy |
| `00ecd01` | 2026-11-29 | feat(worker): report segments, label and model version |
| `f16ec11` | 2026-11-29 | feat(api): validate and store the AI segments, label and model version |
| `f17c802` | 2026-11-29 | feat(api): report confirmations and registrant for songs |
| `f195815` | 2026-11-29 | feat(api): return AI segments, on-chain proof and Retry-After |
| `d91296f` | 2026-11-29 | feat(frontend): rebuild the dashboard as design B (Verdict First) |
| `097d51b` | 2026-11-29 | docs: add design B and describe the new dashboard and API fields |

The commits of milestone 7 are listed in the history of `feat/docker-compose`.

---

## Milestone 8: model v2 (22–23 December 2026)

Branch `feat/model-v2`, not merged. It follows `MODEL_IMPROVEMENTS.md`; P0 and P1 are finished. All results are in [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md), an introduction is in [model-guide.pdf](model-guide.pdf).

- **Worker:** model v2 with one yes/no answer each for time-stretch, pitch shift and plain speed change, trained on edits from librosa, pedalboard and ffmpeg. `MODEL_VERSION` chooses v1 or v2 (default). `compare.py` compares a file with its original.
- **Experiments:** 7,450 test files, evaluation scripts, figures and model cards in `AI/ai-worker/experiments/` and `AI/ai-worker/model_cards/`.
- **API:** accepts the class `resample`. No database change.
- **Dashboard:** says "speed or pitch probably changed" with the closest match, or "no signs of speed or pitch changes", which is no longer shown in the colour of an original.
- **New packages (training only):** pedalboard, scikit-learn, matplotlib. On this machine also SoX, used only for tests.
- **Setup:** weights now belong in `weights/v1/` and `weights/v2/`.
- **Open:** P2 (methods and CNN variants), P3 to be reviewed, P4 (error analysis, speed). Strong echo causes false alarms.

---

## Milestone 9: model v3 and six experiments (23 December 2026)

Branch `feat/model-v3`, built on `feat/model-v2`, not merged. **The worker uses v3.** Results: sections 13 and 14 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md); every version with its code: [experiments/history](../AI/ai-worker/experiments/history/README.md).

- **Final test set:** 12,100 files from 100 songs of another collection (RWC), with other echoes. Listed with checksums in `final.csv`. Every method has answered it once; it is now used up.
- **Audacity:** 650 development files exported from the real program, never used in training.
- **Training clips:** a second WSOLA tool, five resamplers and strong echoes that must be ignored.
- **Bench:** `experiments/lab.py` trains one version with one seed, `ranking.py` compares them on validation songs, `development.py` on the development files.
- **Result:** v3 finds far more edits from unknown tools than v2 (SoX 31.1 against 5.6 %, Audacity 17.8 against 0.8 %) and has fewer false alarms in strong echo, but finds fewer pedalboard edits (50.3 against 71.9 %). v4 to v7 are not better than v3.
- **New packages (training only):** audiotsm, python-stretch, pylibrb, audiostretchy.
- **Worker:** `MODEL_VERSION` chooses v1, v2 or v3 (default). Weights belong in `weights/v3/`, details in `model_cards/v3/`.
- **Final test:** on tools no model trained on, v3 has a rank score of 0.864 and v2 of 0.611 (95 % range of the difference 0.217 to 0.292). v3 flags 23.6 % of these edits and 0.7 % of the unedited originals. With librosa and pedalboard it finds fewer edits than v2.
- **v3 without audiotsm:** about three fifths of the gain on SoX and Audacity remain, so the rest comes from a similar training tool.
- **Rules, SVM and random forest** were fitted again on v3's clips. They hardly find anything from held-out tools.
- **Errors and speed:** nearly all errors are missed edits, and they depend strongly on the song. A whole song takes 0.4 s on a laptop CPU.
- **Open:** a figure comparing the methods.

---

## Milestone 10: versions with signed authors (23 December 2026)

Branch `feat/version-registry`, built on `feat/model-v3`, not merged. It is P1 of the new project plan: from checking one file to recording who made which version from what.

- **Contract:** `registerVersions` stores the file hash, the parents, the hash of the description, the author and the time. The author signs (EIP-712) and the contract checks it. The song functions did not change. **It has to be deployed again.**
- **API:** tracks and versions, two hashes per version (file and sound), the signature check, the history of a track and an integrity check. Songs and versions now share the code that moves entries to the chain, and take turns sending, because they use one wallet.
- **Storage:** files, standard copies (WAV, 44.1 kHz, 24 bit) and descriptions in SeaweedFS, named after their hash. MinIO, named in the plan, is no longer maintained. The usage statistics that SeaweedFS sends by default are switched off.
- **Dashboard:** the page *Versions* to upload a version and sign it with a browser wallet. The browser computes the hashes itself before it asks for the signature.
- **Cost, measured on the test chain:** 82,688 gas for one version without parents, 60,603 each in a batch of 50, 128,322 with one parent and 205,408 with four. A song costs 47,113.
- **New packages:** `@openzeppelin/contracts` (audited signature check), `@aws-sdk/client-s3` (S3 access). FFmpeg is now needed by the API.
- **Tested:** the whole path with real signatures, a changed database entry, changed and missing files and a stopped storage; the page in Edge with a stand-in wallet. **Not tested:** a real MetaMask, and the Docker image of the API with FFmpeg.
- **Open:** comparing versions (P2), the history and integrity views in the dashboard (P6). `blockchain.pdf` does not describe versions; [system-guide.pdf](system-guide.pdf) does.

---

## Milestone 11: what changed between two versions (23 December 2026)

Branch `feat/version-comparison`, built on `feat/version-registry`, not merged. It is P2 of the project plan with a first part of P4. Results: section 15 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md).

- **System guide:** [system-guide.pdf](system-guide.pdf) explains the whole system and the reason for every change. Both guides are built with `docs/build_guide.py`.
- **Version histories:** 40 songs with 23 versions each and a list of the true changes. 20 songs for tuning, 20 for checking, 25 more are reserved for the final evaluation.
- **Fixed:** `compare.py` reported a cut of 5 s as a tempo change of about 20 %. The new `alignment.py` allows jumps. The 1,450 older test pairs are as exact as before.
- **New in the worker:** loudness in LUFS (`loudness.py`), separation into stems (`stems.py`), measures per stem (`measures.py`), names and confidence for changes (`classify.py`, `change_rules.json`), the JSON report (`report.py`) and the check whether a stem is in a mix (`find_stem.py`).
- **Result on the check songs:** all 160 cuts, replaced parts, tempo and pitch changes found, none invented. For 83.6 % of the pairs the list of changes is exactly right, against 75.7 % without separation and 12.3 % with one threshold per type. EQ and reverb on a single stem are found in about half of the cases.
- **Tried and not used:** CLAP embeddings (no gain).
- **New package (experiments only):** transformers, for the embeddings. The separation model comes with torchaudio and is downloaded on first use (320 MB).
- **Open:** the API and the dashboard do not use the report yet (P6), nor does a language model explain it (Milestone 12). Real studio versions were not tested.

---

## Milestone 12: the report in words (23 December 2026)

Branch `feat/version-comparison`, not merged. It is P3 of the project plan. Results: section 16 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md).

- **New in the worker:** the report as single facts (`facts.py`), the text (`describe.py`), the check of every sentence (`check_text.py`) and the connection to Ollama (`language_model.py`).
- **Who does what:** the language model only words the facts. The program decides what is said, adds "probably" and replaces every sentence that fails the check.
- **Result on the clean test (229 reports):** `qwen3.5:4b` said 96.0 % of the facts correctly, `gemma3:4b` 92.8 %. Reading all accepted sentences showed 10 wrong ones among 655; that gap is closed now.
- **Cost:** about 1 s per report on a laptop graphics card, no price per report. A paid API was not tested.
- **Reused** from an earlier project: the notes on Ollama (settings, asking without thinking mode, no examples in the prompt, the most important rule last).
- **New program, optional:** Ollama with a 3.3 GB model. No new Python package.
- **Open:** the API and the dashboard do not show the text yet (P6). The worker service itself may not call other services, so this needs a decision there.

---

## Milestone 13: comparing the approaches (24 December 2026)

Branch `feat/version-comparison`, not merged. It is P5 of the project plan. Results: section 17 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md).

- **New, only for experiments:** hand-written rules (`rule_list.py`), anomaly detection (`unusual.py`), a language model as the only judge (`llm_alone.py`), more test pairs (`extra_pairs.py`) and the comparison (`compare_approaches.py`). The program itself did not change.
- **New test pairs:** 240 harmless copies (120 for tuning, 120 for checking) and 100 changes that no approach has a name for.
- **Result:** the program (logistic regression) is best at naming changes, 82.5 % exactly right against 68.6 % for rules and 65.7 % for a language model on its own.
- **Anomaly detection** notices 99 % of the changes but flags 18.8 % of the harmless copies. A learned yes or no classifier flags 0.6 % and still recognises 91 % of the unknown changes.
- **No new package.**
- **Open:** a sentence like "something was changed that we cannot name", based on the yes or no classifier. It would come with P6 and has to be tested on the final songs.

---

## Milestone 14: comparisons in the API, the command line and the dashboard (24 December 2026)

Branch `feat/version-comparison`, not merged. It is P6 of the project plan.

- **API:** `POST /api/comparisons` compares two versions of a track, or a version with a file that is not registered. The API gives both sounds to the worker, asks the language model through Ollama and lets the worker check the answer. New module `comparisons`, new table `comparisons`.
- **Worker:** a second kind of job in the same loop (`comparison_job.py`). It now takes the oldest job first; before, it took the newest one, so an early upload could wait for a long time.
- **"Something was changed, but the program cannot say what":** the yes or no classifier of milestone 13 is now in the program (`changed.py`, `changed_rule.json`). It gives the same answers as in the experiment on all 660 pairs.
- **Command line:** `npm run wcmm` lists tracks, shows a history, checks a file, compares and registers.
- **Dashboard:** the versions page shows the history as a timeline with a button "What changed since …?". New pages: a comparison (`/comparisons/:id`) and *Check a file* (`/check`), which also leads to the detector when there is no earlier version.
- **Error messages:** a failed comparison no longer shows internal file paths. The reason is in the log of the worker.
- **Docker:** the image of the worker now contains the model that separates the instruments. Ollama stays outside, on the computer itself.
- **Tested end to end** with a separate database, storage and chain: eight signed versions of a test song, every step compared, plus files with an unknown change and a harmless MP3 copy. Also Ollama switched off, a missing file, wrong input, dark mode and 360 px.
  Seven steps: six were named correctly, a louder drum stem was only noticed. Comparing the first with the last version did not name the cut and the tempo change, although both were measured correctly.
- **Docker images:** the API and the worker were built and run as containers next to the test services. The check of a file (FFmpeg inside the image), a comparison and the text from Ollama on the computer all worked. The whole `docker compose up` was not repeated.
- **Time:** a song of 3:39 took 16 s with a graphics card and 58 s without; up to 1.6 GB of graphics memory and 3.1 GB of memory.
- **No new package.**
- **Open:** the yes or no answer has to be tested on the final songs (P7). A real MetaMask was not tested. Comparisons are not deleted.

---

## Milestone 15: evaluation (24 December 2026)

Branch `feat/evaluation`, built on `feat/version-comparison`, not merged. It is P7 of the project plan. Results: section 18 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md).

- **Last test:** 25 songs that nothing was chosen on, each method asked once, the rules for success written down before. On single steps the program names exactly the right changes in 81.6 % of the pairs, on the check songs it was 82.5 %.
- **Several changes at once:** only 44 % (several steps) and 41 % (random mixtures) of the changes are named, but 96 and 92 % of what is named is true. A second set of rules names 65 and 58 % and passed the test. **It is not in the program yet**, because it changes what the program answers.
- **"Something was changed":** 92 % of the unknown changes are noticed on new songs, with 5 false alarms in 200 harmless copies of MUSDB18 songs (2.5 %; on 100 RWC songs it was 19.7 % of 700, see milestone 19). Weak changes are often missed.
- **Text:** all 1,161 sentences of the language model passed the check.
- **Fixed:** comparing two different songs ended in a crash and only said "failed". Now the text says that the files have too little in common, and the comparison page leaves out the measured numbers.
- **Costs:** `npm run gas` in `BLOCKCHAIN` measures the gas, `experiments/costs.py` the time and the electricity.
- **Study with people:** the page and the scoring are ready (`experiments/usefulness.py`). **Nobody has taken part yet.**
- **Moved, same results:** the effects of `experiments/histories.py` are now in one class, so the mixtures can use them. Two histories made again are the same as before.
- **No new package.**
- **Open:** the second set of rules; in 15 of 1,650 pairs a report says that a stem was added and removed at once; the study.

---

## Milestone 16: the second set of rules in the program (26 December 2026)

Branch `feat/evaluation`, not merged. It closes the open points of milestone 15 before the code is simplified (P8). Results: section 18 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md).

- **Worker:** `classify.py` first decides whether one step or several lie between two versions, and then uses `change_rules.json` or the new `several_rules.json`. With several steps it names 65 % of the changes instead of 44 %, in random mixtures 58 % instead of 41 %. The price: 91 and 86 % of the names are true instead of 96 and 92 %, and single steps lose half a point.
- **Fixed:** a report can no longer say that the same stem was added and removed. The surer answer stays; it was the right one in all nine cases on the test songs.
- **Checked:** the program gives the answers of the last test on all 1,650 pairs, except for the six contradictions that are gone.
- **Texts and study:** 700 reports of the final songs and their texts were made again. All 1,343 sentences passed the check. The page of the study now shows the new reports.
- **API, dashboard and format of the report:** unchanged. Comparisons that are already stored keep their old answer, and asking again returns it.
- **No new package.**
- **Open:** the study with people. One report of 700 says that the vocals were removed and also made 61 dB quieter; both describe the same thing.

---

## Milestone 17: the short version (26 December 2026)

It is P8 of the project plan. The code of this repository did not change. The tag `v1.0-submission` marks the full version (commit `6924d1f`).

- **New, separate repository:** `Who-Changed-My-Mix-simple`, made from the tag, with its own history. Only the code that runs, simplified, with a short README in Polish and English.
- **Removed there:** training, experiments, models v1 and v2, comparing without stems, `find_stem.py`, the Python command line tools, the script that registers a folder, the routes `/audio/verify` and `/audio/status/:id`, `isRegistered` in the contract, the gas script, FastAPI and uvicorn (the worker had no endpoints), unused packages and the second Docker Compose file.
- **Size without tests:** 131 source files instead of 197, 9,956 lines instead of 15,529. Most of the difference is in the worker.
- **Same results:** 170 comparisons with their texts and 156 detector answers on real files, 1,800 reports turned into text, 1,601 language model answers and 20,418 sentence checks. No difference in any field that is still there.
- **Same speed:** 3.17 and 3.18 s for a comparison against 3.22 and 3.21 s, 0.22 s for the detector, memory within 1 %.
- **Tests there:** 75 worker, 107 API, 17 contract and 116 dashboard tests pass, with lint.
- **Tested end to end** from a fresh clone with `docker compose up`: three signed versions, history, two comparisons, integrity check, verification, wrong input, the pages in a browser, with and without Ollama. The wallet in a browser was not tested; the command line tool signed.
- **Found, not fixed, in both versions:**
  - Running `docker compose up` or `start` again deploys a new, empty contract on the running chain. Versions registered before show `CHAIN_MISMATCH`.
  - Songs and versions sent right after each other can log `replacement fee too low`. The next try, a few seconds later, works.
- **Weights:** they are shared as a file of the GitHub release `v1.0-submission` under CC BY-NC-SA 4.0. The terms of MUSDB18 allow educational, non-commercial use and do not mention trained models, so this is the careful choice. The READMEs here have the link. The short version, which is the one handed in, has the file in Git with a licence note, so that it runs right after the download.
- **Handed in:** the short version, [Who-Changed-My-Mix-simple](https://github.com/ArseniMokhau/Who-Changed-My-Mix-simple) on GitHub.

---

## Milestone 18: additional measurements for the article (29 December 2026)

Branch `feat/article-data`, not merged, not pushed. **The program was not changed.** Everything new is in `AI/ai-worker/article/`: protocols in `PLAN.md`, results in [REPORT.md](../AI/ai-worker/article/REPORT.md), tables in `results/`.

- **Smallest changes (A1):** 97 versions of 45 songs, each with one change of a known strength. The right name comes in 90 % of the pairs from 1 dB of volume, 3 dB of equaliser, 2 s, 2 % of tempo or 50 cents. Smaller changes are measured correctly, but the learned rules give them no name.
- **Places (A2):** cuts and replaced parts are found within 0.05 s in the middle when one thing was changed.
- **Other effect programs (A3):** as good with Audacity as with SoX (78 %), worse with FFmpeg (70 %), because the echo of a real church is seldom called reverb.
- **Other kinds of engines (A4):** v3 finds 29 and 14 % of the edits. It is not better than v2 there.
- **Speed changes (A5):** SoX and Audacity make the same file, so they are no held-out test for that. Sections 14 and 19 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md) say so now.
- **Attacks on the registry (B4):** 13 of 15 kinds are always found.
- **Found, not fixed:** the integrity check does not notice a description that was edited in the database. The system guide said that it does; the text is corrected, and the READMEs list the gap.
- **Fault in our own script, fixed:** the first FFmpeg reverb files had no reverb. The 90 pairs were made again, the first answers are kept.
- **Readers (B5):** two sheets with 150 sentences are ready. The result came later, see milestone 20.
- **Left out:** a published method, a second data set, real versions, and the engine élastique.
- **Tests:** 17 new ones, 214 in the worker.
- **No new package.** Audacity 3.7.9 (portable, GPL 3) is needed only to repeat A3 and A4, because it is the second effect program.

---

## Milestone 19: small fixes (29 December 2026)

Branch `fix/small-fixes`, made from `feat/article-data`. No model was trained again, and no stored rule, weight or threshold changed. The same fixes are in the short version.

- **Texts edited in the database are noticed.** The integrity check compares every field with the signed description. New in the answer: `record` (`VALID`, `CHANGED`, `UNAVAILABLE`) and `changedFields`. The dashboard and `wcmm.mjs` show both. The attacks of milestone 18 and five new ones were run again: an edited description is found 20 of 20 times, before 0 of 20 (`article/results/registry_attacks_after_fix.csv`).
- **`docker compose up` again keeps the contract.** `scripts/deploy.ts` first asks the chain whether the contract is still there, with the same code and registrar. A restart of the chain still empties it. So does `--build`: Docker builds an image with a new number each time and replaces the container, even without a change. The READMEs say when to use it.
- **State of the worker.** It writes a sign of life to Redis every 5 seconds. `GET /api/worker` returns `alive`, the last sign, the model version and the number of waiting jobs, and answers within about 2 seconds without Redis too. The header of the dashboard shows it.
- **Dashboard:** the header says WCMM, a segment without signs has a dash and "No signs found" instead of "O" for original, and the row of main numbers stands above the result.
- **Small changes of tempo, pitch and cuts get a name.** When no learned rule names one of these but the measured value reaches a fixed limit (0.3 %, 0.15 semitones, 0.3 s), it is reported as "measured", without a percentage. New field `measured` in every change of the report. Limits and protocol were committed before the test. On 100 new songs cuts and tempo changes from 0.5 s and 0.5 %, and pitch from 25 cents, are named in every pair, and no harmless copy is flagged on top (0 of 700). See section 20 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md).
- **Found, not fixed:** a cut of 0.1 s is called a change of tempo in 77 of 100 pairs. And the program, old and new, flags 19.7 % of the 700 harmless copies of these songs, against 2.5 % on MUSDB18 (5 of 200).
- **Tests:** 21 contract, 138 API, 124 dashboard and 226 worker tests.
- **No new package.**

---

## Milestone 20: readers, and clear sentences about cuts (30 December 2026)

Branch `fix/unclear-sentences`. No model, stored rule, weight or threshold changed. The sentences, the check and the README are changed in the short version too.

- **Readers (B5):** two people, one sheet each, found 147 of 150 sentences right (98.0 %, 95 % range 94.3–99.3), with the same verdict for every sentence. See [REPORT.md](../AI/ai-worker/article/REPORT.md).
- **Cuts:** the three others said "cut … by 4.9 s". A cut now has its length and its place, "A part of 4.9 s was cut out at 1:12.", and the check rejects "cut … by X s" and cuts without one of the two. It rejects 23 of 3,041 stored sentences.
- **Stems:** the model gets "the tone of the vocals" instead of "tone" and "the vocals", so it no longer writes "the tone on the vocals". The same for volume, tempo and pitch.
- **Tested with the language model** on the check songs: 587 of 588 new sentences pass. See section 16 of [EXPERIMENTS.md](../AI/ai-worker/EXPERIMENTS.md).
- **False alarms:** wherever 2.5 % is given, it now says that this is for MUSDB18 songs and that it was 19.7 % on 100 RWC songs.
- **Left as it is:** the place of a replaced part is still given in seconds ("from 8.0 s to 13.0 s").
- **Tests:** 21 contract, 138 API, 124 dashboard and 238 worker tests.
- **No new package.**

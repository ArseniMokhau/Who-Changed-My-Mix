# 🎵 WCMM: Who changed my mix?

**Blockchain + AI for auditing song versions** · [Polski](README.md) | English

![Next.js](https://img.shields.io/badge/Next.js-black?style=flat&logo=next.js)
![NestJS](https://img.shields.io/badge/NestJS-E0234E?style=flat&logo=nestjs&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat&logo=pytorch&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat&logo=redis&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?style=flat&logo=postgresql&logoColor=white)
![Solidity](https://img.shields.io/badge/Solidity-363636?style=flat&logo=solidity&logoColor=white)

A system for checking whether an audio file is a registered original or an edited copy. Original songs are fingerprinted and registered on a blockchain; uploaded files are checked against that registry and analysed by a neural network that looks for edits such as time-stretching and pitch-shifting.

Developed as a Team Research Project at the Gdańsk University of Technology. It is a **proof of concept**: everything runs locally, the blockchain is a local test chain, and the NestJS backend will be replaced by a C# backend later.

---

## Contents

- [How it works](#how-it-works)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [The parts in detail](#the-parts-in-detail)
- [API reference](#api-reference)
- [Configuration](#configuration)
- [Tests and checks](#tests-and-checks)
- [Known limitations](#known-limitations)
- [Further documentation](#further-documentation)
- [Team](#team)

---

## How it works

Every upload goes down two paths at once.

1. **Blockchain path (fast).** The API computes the SHA-256 hash of the file and looks it up among the registered originals. The `songs` table in PostgreSQL is a fast index of the chain; when it says a song is registered, the API double-checks with a free read from the `AudioRegistry` smart contract. The answer comes back with the upload response.
2. **AI path (slow).** The API puts a job on a Redis queue. A Python worker turns the audio into a Mel spectrogram, runs it through a CNN and posts the result back to the API through a webhook, also when the analysis fails.

**Versions** record the history of a track: its stems, drafts, mixes and masters.

1. The API stores the file and a standard copy (WAV, 44.1 kHz, 24 bit) in off-chain storage, together with a JSON file that describes the version: type, author, time, what changed, source and parents.
2. The author's browser wallet signs the hash of the file, the hashes of the parents and the hash of the description. The browser first computes the hashes itself, so nobody signs something else by accident. Signing is free.
3. The backend sends signed versions to the contract and pays for the transaction. The contract checks the signature, so the backend cannot invent an author.
4. An integrity check tells which registered version a file is, who signed it, when, where it stands in the history, whether the stored files are still intact, and whether the texts in the database are still the signed ones. If only the tags of a file changed, it reports the same sound in another file.
**Comparisons** say what was changed between two versions, or between a version and a file that is not registered.

1. The API hands both sounds to the AI worker. The worker lines them up, separates the instruments, measures each one and names the changes. The report is ready at this point, with a text of fixed sentences.
2. If [Ollama](https://ollama.com) is running, the API asks a small language model to word the text. The worker checks every sentence against the report and replaces those that do not fit. If Ollama does not answer, the fixed sentences stay.
3. When something was changed that the program has no name for, it says: "Something was changed, but the program cannot say what."

A song of 3:39 took 16 s with a graphics card (RTX 4060) and 58 s without one.

**Registering an original** writes its hash to the chain. A chain write takes blocks to settle, so the API never waits for it: the song is saved as `PENDING`, and a background job sends all waiting songs in one `registerBatch` transaction every few seconds and marks them `CONFIRMED` once enough blocks are on top.

The **dashboard** shows the chain status, totals, both forms and the latest results, and refreshes itself while something is still in progress.

```text
 Browser (dashboard :3001)
        │ HTTP
        ▼
 NestJS API (:3000) ──── PostgreSQL (songs, audio_metadata, tracks, versions, comparisons)
   │        │   ▲
   │        │   └── webhook with the AI result
   │        ▼
   │     Redis queue ──► Python AI worker (:8000)
   │
   ├── HTTP ──► Ollama (:11434), optional, words the comparisons
   │
   ├── S3 ──► SeaweedFS (:8333) with the files of the versions
   │
   └── JSON-RPC ──► Hardhat node (:8545) with the AudioRegistry contract
```

---

## Tech stack

- **Frontend:** Next.js 16 (React 19), TypeScript, Tailwind CSS 4, TanStack Query, Vitest
- **Backend API:** NestJS 11, TypeScript, TypeORM, Bull, ethers 6, Jest
- **AI worker:** Python 3.14, FastAPI, PyTorch, torchaudio, librosa, pytest, ruff
- **Database and queue:** PostgreSQL 15, Redis 7
- **Off-chain storage:** SeaweedFS (S3-compatible), FFmpeg for the standard copies
- **Blockchain:** Solidity 0.8.28, Hardhat 3, mocha and chai
- **Infrastructure:** Docker Compose

---

## Project structure

```text
/
├── API/
│   ├── docker-compose.yml   # PostgreSQL, Redis, file storage, local chain and its deploy job
│   └── main-api/            # NestJS API: uploads, songs, versions, comparisons, verifications, blockchain, webhooks
├── AI/
│   └── ai-worker/           # FastAPI worker: queue consumer, model, training scripts
├── BLOCKCHAIN/              # Hardhat project: AudioRegistry contract, tests, deploy script
├── FRONTEND/
│   └── frontend/            # Next.js dashboard (src/app, src/api, src/components, src/lib)
├── docs/
│   ├── blockchain.pdf       # How the blockchain part works, with the code explained
│   ├── system-guide.pdf     # How the whole system works and why, for beginners
│   ├── model-guide.pdf      # The same for the audio model
│   ├── design-b-verdict-first.png  # The dashboard design
│   └── CHANGES.md           # Every change made between 20 and 29 November 2026
├── docker-compose.yml       # The whole project in one command (includes API/docker-compose.yml)
└── CLAUDE.md                # Project rules for code, API, tests and commits
```

---

## Prerequisites

- **Node.js 22.13 or newer** (developed with Node 24). Hardhat 3 refuses to start on older versions.
- **Python 3.14** for the AI worker.
- **Docker Desktop**: enough on its own to run the whole project. Node.js and Python are only needed to run or develop the parts in consoles.
- **FFmpeg** on your `PATH`, for the API (standard copies of versions, `FFMPEG_PATH` for another place) and for training (`prepare_musdb.py`). The Docker image of the API has its own. The worker itself decodes audio with `soundfile`, so uploads must be in a format it reads, such as WAV, FLAC or MP3.
- **A browser wallet** such as MetaMask, only to sign versions.
- **Trained model weights** at `AI/ai-worker/weights/v3/mixauditor-v3.pt` (and `weights/v2/mixauditor-v2.pt` or `weights/v1/mixauditor.pt` for the older models). Weight files are not in Git. Download [mixauditor-v3.pt](https://github.com/ArseniMokhau/Who-Changed-My-Mix/releases/download/v1.0-submission/mixauditor-v3.pt) from the [release](https://github.com/ArseniMokhau/Who-Changed-My-Mix/releases/tag/v1.0-submission) and put it in that folder, or train the models yourself (see [AI worker](#ai-worker)). The SHA-256 of the v3 file is `28926464ad3ce93542f6b84b5d0d6f8de78bf9abfdaa8b79353c4d5df260d47a`. Without them every analysis ends as `failed` with the reason.

---

## Quick start

### Everything with one command (Docker)

```bash
docker compose up -d --build
```

Run it in the repository root. It builds and starts PostgreSQL, Redis, the file storage, the local chain (and deploys the contract), the API, the AI worker and the dashboard. The first build takes several minutes, mostly for PyTorch and the model that separates instruments.

Use `--build` for the first start and after a change to the code. Otherwise `docker compose up -d` is enough. With `--build` Docker replaces the chain container even if nothing changed, and the chain starts empty.

The language model is not part of it. Install [Ollama](https://ollama.com) on your computer, run `ollama pull qwen3.5:4b` once (3.3 GB) and leave Ollama running. Without it everything works, but the comparisons keep their fixed sentences.

- Dashboard: http://localhost:3001
- API: http://localhost:3000
- Chain: http://localhost:8545

The worker uses the trained weights from `AI/ai-worker/weights/` on your machine; without them every analysis ends as `failed`. `docker compose logs -f api ai-worker` shows what is happening, and `docker compose down` stops everything (the chain is wiped; the database is kept until `docker compose down -v`).

The root `docker-compose.yml` includes `API/docker-compose.yml`, so use one or the other: both publish the same ports. Stop one before starting the other.

### Parts in consoles (for development)

Run each block in its own terminal, from the repository root.

```bash
# 1. PostgreSQL, Redis, the file storage, the local chain and the contract deployment
cd API
docker compose up -d postgres redis storage blockchain blockchain-deploy
```

```bash
# 2. The API on http://localhost:3000
cd API/main-api
npm install
npm run start:dev
```

```bash
# 3. The AI worker on http://localhost:8000
cd AI/ai-worker
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 8000
```

```bash
# 4. The dashboard on http://localhost:3001
cd FRONTEND/frontend
npm install
npm run dev
```

Open http://localhost:3001. The badge in the top right should say **Chain online**. Register a file under *Register an original*; *Your latest registration* follows it to `Confirmed` in about 20–30 seconds. Dropping the same file under *Verify a file* then shows **Registered original** and, a moment later, the AI result.

To fill the registry with many songs at once:

```bash
cd API/main-api
npm run register:folder -- "path/to/folder" "Optional Artist"
```

---

## The parts in detail

### Blockchain

`BLOCKCHAIN/` is a Hardhat 3 project with one contract, `AudioRegistry`. For versions (`registerVersions`) it stores the file hash, the parents, the hash of the description, the author and the time, after checking the author's signature. For songs it stores, for each SHA-256 hash, when it was registered and by which account. Only the backend's wallet (the *registrar*) can register; anyone can read for free. `registerBatch` skips hashes that are already registered, so a batch can be sent again safely after a timeout.

The local chain mines **one block every 12 seconds** on purpose, like Ethereum, so the slow-write design is exercised every day. `BLOCK_TIME=0` mines instantly.

```bash
# Console instead of Docker
cd BLOCKCHAIN
npm install
npm run node                # terminal 1: chain on http://127.0.0.1:8545 (chain id 31337)
npm run deploy:localhost    # terminal 2: writes deployments/localhost.json
```

The deploy step writes `BLOCKCHAIN/deployments/localhost.json` (address, chain id, ABI); the API reads this file and picks up a new deployment without a restart. The chain lives in memory: restarting it wipes every block, and `docker compose up -d` runs the deploy job again. The job keeps the contract if it is still on the chain, so songs and versions registered before stay valid. More in [BLOCKCHAIN/README.md](BLOCKCHAIN/README.md) and [docs/blockchain.pdf](docs/blockchain.pdf).

### API

`API/main-api/` is a NestJS application on port 3000 (`PORT` to change it).

- `songs` module: registering originals, the background batcher that moves them onto the chain, and the song list.
- `versions` module: tracks and their versions, the signature check, the background batcher for versions and the integrity check.
- `comparisons` module: starts comparisons, takes the results of the worker and asks the language model.
- `storage` module: the only code that talks to the file storage.
- `audio` module: uploads, verifications, the queue for the AI worker and the webhook for its results.
- `blockchain` module: the only code that talks to the chain, through ethers.

TypeORM creates and updates the tables itself (`synchronize: true`, development only). The database and Redis connection settings come from environment variables (see [Configuration](#configuration)); the defaults match `API/docker-compose.yml`.

### Command line

The same things without the dashboard, from `API/main-api` with the API running. `--json` prints the raw answer.

```bash
npm run wcmm -- tracks
npm run wcmm -- history <track id>
npm run wcmm -- check path/to/file.wav
npm run wcmm -- compare <version id> <version id or path/to/file.wav>
npm run wcmm -- register path/to/mix.wav --track "My song" --type mix --author Anna --change mix --parent <version id>
```

`register` signs with the key in `WCMM_PRIVATE_KEY`. Use a test key there, never one that holds money.

### AI worker

`AI/ai-worker/` is a FastAPI app that reads jobs from the Redis queue `bull:audio-analysis`, analyses the file and posts the result to `POST /audio/webhook/ai-result`.

The model (`model.py`, version v3) listens to 3-second segments and gives one yes/no answer per edit: `time_stretch`, `pitch_shift` and `resample` (a plain speed change, pitch included). It sees each segment as two spectrograms and a picture made for pitch. Reverb, strong echo, EQ, compression and MP3 are added to its training clips at random, so that it learns to ignore them. Each answer is averaged over up to 20 segments; above 0.5 the edit counts as found, so one file can have several. The `label` is the most likely edit and the score its average probability. The model often confuses the three edits, so the dashboard says "speed or pitch probably changed" and names the type only as the closest match. The older v2 (without the pitch picture) and v1 (one class per segment, only time-stretching and pitch-shifting) are still available with `MODEL_VERSION=v2` or `v1`. Results, methods and limits are in [EXPERIMENTS.md](AI/ai-worker/EXPERIMENTS.md); [docs/model-guide.pdf](docs/model-guide.pdf) explains the model and its code to beginners.

`compare.py` compares a suspect file with its original and estimates the tempo, pitch, volume, EQ and dynamics changes and the parts that differ: `python compare.py original.wav suspect.wav`. `report.py` uses it, so its results are in the dashboard.

`report.py` goes further and names what was done between two versions: `python report.py original.wav suspect.wav`. It splits both files into drums, bass, vocals and the rest, compares each part and returns JSON with every change (type, stem, amount, confidence), the places that differ and all measures. `--no-stems` is much faster but cannot name the stem. On first use it downloads the separation model (Hybrid Demucs, 320 MB). `python find_stem.py mix.wav drums.wav` checks whether a stem is really in a mix. Methods and results: [EXPERIMENTS.md, section 15](AI/ai-worker/EXPERIMENTS.md#15-naming-the-changes-between-two-versions).

`describe.py` turns such a report into sentences: `python report.py a.wav b.wav > report.json`, then `python describe.py report.json`. A small language model on your own computer words them, and a script checks every sentence against the report. A sentence that fails is replaced by a fixed one. It needs [Ollama](https://ollama.com) and once `ollama pull qwen3.5:4b` (3.3 GB). Without Ollama, or with `--no-llm`, the whole text consists of fixed sentences. Methods and results: [section 16](AI/ai-worker/EXPERIMENTS.md#16-a-text-from-a-language-model-checked-against-the-report).

We also compared other approaches on the same 440 pairs of files. The small learned model that the program uses gave exactly the right list of changes for 82.5% of the pairs (81.8% since it has a second set of rules for several changes at once), hand-written rules for 68.6%, and a language model on its own for 65.7%. Anomaly detection notices 99% of the changes, but it also flags 19% of the harmless copies, such as MP3 files. Details: [section 17](AI/ai-worker/EXPERIMENTS.md#17-which-approach-is-best). The last test on 25 songs kept for it, pairs with several changes and the costs are in [section 18](AI/ai-worker/EXPERIMENTS.md#18-last-test-several-changes-new-songs-and-costs).

With the result the worker sends every analysed segment (`index`, `startSec`, `endSec` and the probability of each class) and the `modelVersion` (weights file name and when it was written). The summary logic is in `analysis_result.py`.

When the analysis fails (missing weights, a file that cannot be decoded), the worker still reports it, and the upload ends as `failed` with the reason instead of waiting forever.

Training the model:

```bash
cd AI/ai-worker
pip install -r requirements-train.txt
# set MIXAUDITOR_DATA to path/to/data first
python prepare_musdb.py path/to/musdb18 path/to/data/sources   # decode MUSDB18 to 44.1 kHz WAV (needs FFmpeg)
python make_pool.py path/to/data/sources path/to/data/pools-v3 --echoes path/to/echoes   # make the edited training clips
python -m experiments.unseen_clips unseen                      # validation clips from a tool that training never sees
python -m experiments.unseen_clips whole                       # validation clips with whole-semitone shifts
python -m experiments.lab v3 --seed 0                          # train
python -m experiments.lab v3 --seed 0 --export
cp weights/v3/worker_seed0.pt weights/v3/mixauditor-v3.pt      # the file the worker loads
python make_examples.py path/to/data/sources/test examples     # optional: example edited clips to try
```

The training data is MUSDB18, used for educational purposes only: Z. Rafii, A. Liutkus, F.-R. Stöter, S. I. Mimilakis, R. Bittner, *The MUSDB18 corpus for music separation*, 2017, [doi:10.5281/zenodo.1117372](https://doi.org/10.5281/zenodo.1117372). Neither the audio nor the weights are in Git. The trained weights are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), for educational, non-commercial use only.

### Frontend

`FRONTEND/frontend/` is a Next.js dashboard on port 3001, built after design B, "Verdict First" ([docs/design-b-verdict-first.png](docs/design-b-verdict-first.png)):

- **Versions page** (`/versions`): choose a track, add a version and sign it with a wallet, see the history as a timeline with authors, and compare two versions or a version with a file.
- **Comparison page** (`/comparisons/:id`): both files, the text and where it comes from, the claim of the author next to the measurement, the found changes with their confidence, a strip with the places that differ, and the measurements.
- **Check a file** (`/check`): which registered version is this, who signed it, and is everything still intact? A file that is not registered can be compared with a version, or given to the detector.
- **Header:** links to *Recent checks*, *Registry*, *Versions* and *Check a file*, and the chain status ("Chain online · block N").
- **Hero:** a toggle between *Verify a file* (a drag-and-drop zone for WAV, FLAC or MP3) and *Register an original* (file, title, optional artist).
- **Result card:** one plain sentence that answers both questions (for example "Not a registered original, and its speed or pitch was probably changed."), four step tiles (hashed the file → registry → model → verdict with the score against the 0.50 line), a chart with one bar per 3-second segment, the note on which edits the model recognises, explanations for chain problems, AI failures and the 2-minute timeout, and an expandable on-chain proof.
- **Totals:** originals on chain, on their way to chain, files checked, looked modified.
- **Recent checks:** clicking one opens it in the result card.
- **Your latest registration:** the registration made in this browser as a stepper (Saved → Submitted → Confirming n of N → Confirmed), or a compact list when several are on their way.

Colour never stands alone: every state also has an icon and text. Blue means original or registered, orange means modified, red is only for errors. Text contrast is at least 4.5:1 and touch targets at least 44 px. The page refreshes quickly while something is in progress and slowly otherwise, works down to 360 px wide and follows the system's light or dark mode.

---

## API reference

| Endpoint | What it does |
|---|---|
| `POST /api/songs` (multipart: `file`, `title`, optional `artist`) | Registers an original. Saved as `PENDING`; 201 with `Location`, or 200 with the existing song if the same file was registered before. |
| `GET /api/songs` | Newest songs (`?limit`, default 50, max 200) and `counts` of songs in each status. |
| `GET /api/songs/:id` | One song: `PENDING` → `SUBMITTED` (transaction sent) → `CONFIRMED`, or `FAILED` after the last attempt. `blockNumber` is set as soon as the batch is mined; `confirmations` (current block − `blockNumber` + 1) counts up to `requiredConfirmations`. Confirmed songs also have `registeredAt` and `registrant`. |
| `POST /api/verifications` (multipart: `file`) | Checks a file against the chain and queues the AI analysis. 201 with `Location`. |
| `GET /api/verifications` | Newest verifications (`?limit`, default 20, max 100) with `total` and `manipulated` counts. |
| `GET /api/verifications/:id` | One verification: `blockchain.match`, the matched song, `updatedAt`, and `ai` with `status` (`PENDING`, `COMPLETED`, or `FAILED` with `error`), `score`, `isManipulated`, `label`, `segments` and `modelVersion`. For a `REGISTERED` file also `blockchain.proof`: `blockNumber`, `confirmations`, `txHash`, `registrar`, `registeredAt`. While the AI is pending the response has `Retry-After: 2`. |
| `POST /api/tracks` (JSON: `title`, optional `artist`), `GET /api/tracks` | Creates a track (201 with `Location`), lists the newest (`?limit`, default 50, max 200). |
| `GET /api/tracks/:id` | A track with its whole history: every version with `generation`, `parentIds`, `childIds` and `isLatest`. |
| `POST /api/tracks/:id/versions` (multipart: `file`, `artifactType`, `changeType`, `authorName`, `authorAddress`, optional `source`, `description`, repeated `parentIds`) | Uploads a version. 201 with `Location`, status `AWAITING_SIGNATURE` and a `signatureRequest` for the wallet (EIP-712). |
| `PUT /api/versions/:id/signature` (JSON: `signature`) | Accepts only the author's signature. Then the version goes `PENDING` → `SUBMITTED` → `CONFIRMED`, like a song. Sending it again for a `FAILED` version starts over. |
| `GET /api/versions/:id`, `GET /api/versions/:id/metadata` | One version, and its description byte for byte: the SHA-256 is the `metadataHash`. |
| `POST /api/integrity-checks` (multipart: `file`) | Which registered version is this? `match` is `EXACT_FILE`, `SAME_AUDIO` or `NONE`; each match has the version, track, place in the history, `chain` (values below), the state of the stored files, and `record`: `VALID`, `CHANGED` when the database no longer says what was signed (`changedFields` names the fields), or `UNAVAILABLE`. Nothing is saved, so the answer is 200. |
| `POST /api/comparisons` (multipart or JSON: `originalId` and either `suspectId` or `file`) | Compares a version with another one of the same track, or with a file. 201 with `Location`, or 200 when the same comparison was already made. |
| `GET /api/comparisons`, `GET /api/comparisons/:id` | Newest comparisons (`?limit`, default 20, max 100), or one: `status` (`PENDING`, `COMPLETED`, `FAILED`), `report`, `text` and `textStatus`: `WRITING` while the language model is asked, `CHECKED` when its sentences passed, otherwise `FIXED`. |
| `PUT /api/comparisons/:id/result`, `PUT /api/comparisons/:id/text` | Used by the AI worker. |
| `GET /api/blockchain` | Whether the chain answers, the current block and whether the contract is deployed. Always 200. |
| `GET /api/worker` | Whether the AI worker is running (`alive`), its last sign of life, the model version and the number of waiting jobs. Always 200. |
| `POST /audio/verify`, `GET /audio/status/:id` | Older verify routes, same flow as `/api/verifications`. |
| `POST /audio/webhook/ai-result` | Used by the AI worker: `completed` with `score`, `isManipulated`, `label`, `segments` (at most 20) and `modelVersion`, or `failed` with `error`. The body is validated; a 400 lists every problem. |

Values of `blockchain.match`:

| Value | Meaning |
|---|---|
| `REGISTERED` | This exact file is registered and the chain confirms it. |
| `PENDING` | The file is registered but not on the chain yet. |
| `NOT_REGISTERED` | No registered original has exactly this file. |
| `CHAIN_MISMATCH` | The database says the file is registered, but the chain does not know it (usually the chain was wiped). |
| `CHAIN_UNAVAILABLE` | The chain could not be reached to confirm it. |

Errors are JSON with `statusCode` and `message`. Invalid input gives 400, an unknown id 404, and 503 means that the file storage, FFmpeg or the contract is missing.

`artifactType` is `stem`, `mix`, `master` or `draft`. `changeType` is `initial` for a version without parents, otherwise `edit`, `mix`, `master`, `metadata` (tags only, the API checks that the sound is the same) or `other`.

---

## Configuration

All settings are optional for local use.

| Variable | Used by | Default | Meaning |
|---|---|---|---|
| `PORT` | API | `3000` | API port. |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | API | `localhost`, `5432`, `admin`, `password`, `whocangedmymix` | PostgreSQL connection. |
| `REDIS_HOST`, `REDIS_PORT` | API, AI worker | `localhost`, `6379` | Redis connection. |
| `API_URL` | AI worker | `http://localhost:3000` | Where the worker posts its results. |
| `MODEL_VERSION` | AI worker | `v3` | Which model to use: `v1`, `v2` or `v3`. |
| `LLM_ENABLED` | API | `true` | `false` keeps the fixed sentences and never asks a language model. |
| `LLM_URL` | API, `describe.py` | `http://127.0.0.1:11434` | Where Ollama answers. In Docker Compose it is Ollama on your computer. |
| `LLM_MODEL` | API, `describe.py` | `qwen3.5:4b` | Language model that words the report. |
| `LLM_TIMEOUT_SEC` | API, `describe.py` | `180`, `120` | Longest wait for an answer. The first one also loads the model. |
| `COMPARE_STEMS` | AI worker | `true` | `false` compares without separating the instruments: much faster on a slow computer, but a changed stem is not named and unknown changes are not noticed. |
| `API_URL`, `WCMM_PRIVATE_KEY` | command line tool | `http://localhost:3000`, none | API address, and the key that signs registered versions. |
| `BLOCKCHAIN_RPC_URL` | API | `http://127.0.0.1:8545` | Chain node. |
| `BLOCKCHAIN_DEPLOYMENT_FILE` | API | `../../BLOCKCHAIN/deployments/localhost.json` | Deployment file, relative to `API/main-api`. Reloaded when it changes. |
| `BLOCKCHAIN_PRIVATE_KEY` | API | Hardhat test account #0, chain 31337 only | Registrar wallet. Required on any other chain. |
| `BLOCKCHAIN_CONFIRMATIONS` | API | `2` | Blocks needed before a song is `CONFIRMED`. |
| `BLOCKCHAIN_BATCH_INTERVAL_MS` | API | `5000` | How often waiting songs are sent. |
| `BLOCKCHAIN_BATCH_SIZE` | API | `100` | Maximum songs per transaction. |
| `BLOCKCHAIN_SUBMIT_TIMEOUT_MS` | API | `120000` | A transaction not mined in this time is sent again. |
| `BLOCKCHAIN_MAX_ATTEMPTS` | API | `3` | Attempts before a song is `FAILED`. |
| `BLOCKCHAIN_READ_TIMEOUT_MS` | API | `3000` | Timeout for chain reads. |
| `STORAGE_ENDPOINT`, `STORAGE_REGION`, `STORAGE_BUCKET` | API | `http://127.0.0.1:8333`, `us-east-1`, `versions` | S3-compatible storage. The bucket is created when needed. |
| `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY` | API, storage | `wcmm`, `wcmm-local-secret` | Storage login, for local use only. |
| `STORAGE_TIMEOUT_MS` | API | `10000` | Timeout for the storage. |
| `FFMPEG_PATH`, `FFMPEG_TIMEOUT_MS` | API | `ffmpeg`, `60000` | Program for the standard copies, and its timeout. |
| `BLOCK_TIME` | chain | `12` | Seconds between blocks. `0` mines instantly. |
| `RPC_URL` | deploy script | `http://127.0.0.1:8545` | Node the deploy script connects to. |
| `REGISTRAR_ADDRESS` | deploy script | deployer (account #0) | Account allowed to register hashes. |
| `NEXT_PUBLIC_API_URL` | dashboard | `http://localhost:3000` | API address. Fixed at build time. |
| `NEXT_PUBLIC_CHAIN_RPC_URL` | dashboard | `http://localhost:8545` | Chain address given to a wallet that does not know the chain. Fixed at build time. |

---

## Tests and checks

| Part | Commands | What runs |
|---|---|---|
| Blockchain | `cd BLOCKCHAIN` · `npm test` · `npm run typecheck` | 21 contract tests |
| API | `cd API/main-api` · `npx jest` · `npm run build` | 138 unit tests. The standard copy tests need FFmpeg. |
| AI worker | `cd AI/ai-worker` · `pip install -r requirements-dev.txt` · `pip install -r requirements-train.txt` · `python -m pytest` · `python -m ruff check --line-length 125 analysis_result.py settings.py webhook.py heartbeat.py detector.py edits.py dataset.py make_pool.py compare.py alignment.py loudness.py measures.py stems.py classify.py report.py find_stem.py changed.py comparison_job.py facts.py describe.py check_text.py language_model.py experiments article tests` | 238 tests (webhook payload, sign of life, segment summary, settings, detector, edit generator, test sets, thresholds, comparison, loudness, naming changes, checked texts, version histories, several changes at once, comparison of approaches, scoring of the study, ranking of experiments, additional measurements for the article). The edit tests need FFmpeg and SoX. |
| Frontend | `cd FRONTEND/frontend` · `npm test` · `npm run typecheck` · `npm run lint` · `npm run build` | 124 tests (headline, comparison, integrity check, worker state, history, segment chart, result steps, stepper, formatting, wallet, checks before signing) |

Run the frontend tests from PowerShell or cmd. From Git Bash the lower-case drive letter in the path makes Vitest load itself twice and fail.

---

## Known limitations

- **Exact copies only on the chain.** The fingerprint is the SHA-256 of the file bytes, so re-encoding or trimming gives a different hash. Recognising edited versions is the AI's job.
- **The AI misses many edits.** It listens only for speed and pitch changes. In our final test on 100 new songs it flagged 76% of files edited with librosa, 38% with pedalboard and 33% with ffmpeg. Of the files edited with two tools it was not trained on, it flagged 30% (SoX) and 18% (Audacity). It found about a quarter of the plain speed changes. The results differ a lot from song to song. So "no signs found" does not prove that a file is original.
- **Naming changes was tested on synthetic versions only.** On 25 songs kept for the last test, `report.py` found every cut, replaced part, tempo and pitch change, and the exact list of changes for 81% of the pairs. An equaliser or reverb on a single stem is found only about half of the time. Real studio sessions and stereo changes were not tested.
- **Small changes get no name.** Cuts from 0.5 s, tempo changes from 0.5% and pitch changes from a quarter of a semitone are always named in our test, the small ones as "measured". A cut of 0.1 s is often called a change of tempo. For the others the right name comes in nine of ten cases from about 1 dB of volume, 3 dB of equaliser and 2 s of a replaced part. Reverb, and any change to a single stem, never reached that share. The echo of a real church was always noticed, but called reverb in only 6 of 45 songs.
- **Many changes at once are harder.** With several changes between two versions, or 2 to 5 at once, the program names only about 64% of them, and about 90% of what it names is true. A change to a single instrument is almost never among them. Compare step by step where you can. Two files that share less than 10% of their sound are not compared at all; an early draft against a finished mix can be such a case.
- **"Something was changed" misses weak changes.** On the 25 songs of the last test this second opinion noticed 92% of the clear changes without a name, with 5 false alarms in 200 harmless copies (2.5%). That is for MUSDB18 songs; on 100 RWC songs it was 19.7% of 700 copies. Very quiet hiss or a light tremolo was never noticed.
- **The text can only be as good as the report.** `describe.py` checks its sentences against the report, not against the sound. On its own the language model worded 96% of the facts correctly. Two people read 150 sentences that had passed the check, and both found 147 of them right. The text is in English.
- **Harmless copies are flagged more often in some music.** On 100 songs of another collection (RWC) the comparison flagged 19.7% of 700 copies that were only saved again, mostly as MP3 or Opus, and 7% got the name of a change, mostly reverb on one stem. On the 25 MUSDB18 songs of the last test 2.5% were flagged (5 of 200).
- **False alarms are rare but happen.** In the final test about 1% of the unedited files were flagged by mistake, nearly always the same one or two songs, and 0–2% in the strong echo of two churches. In an earlier test in a train station it was 5%. Real live recordings were not tested.
- **A signature proves an account, not a person.** Whoever has the wallet's key can sign. The author's name is only text. Wallets that are contracts themselves are not supported.
- **First come, first served.** A file can be registered once, in one track, by whoever signs it first.
- **The same sound is recognised only bit by bit.** Decoding MP3 or changing the sample rate can differ between FFmpeg versions; the description names the version used. A different FFmpeg can miss the same sound, but not invent it.
- **No accounts.** Anyone who can reach the API can add tracks and upload proposals, and these are not cleaned up.
- **The local chain forgets.** It lives in memory. After a restart, songs and versions registered earlier show up as `CHAIN_MISMATCH` until they are registered again.
- **Shared test account.** The deployer and the registrar are both Hardhat test account #0, whose key is public. Use a separate key for anything real.
- **Docker is for local use.** The images run development settings (`synchronize: true`, the public Hardhat test key, the chain in memory) and are not meant for deployment.
- **Error format.** Errors use NestJS's default JSON, not ProblemDetails.
- **Existing databases.** `audio_metadata.createdAt` became `timestamptz`. TypeORM re-creates the column on the next start and resets old upload times; to keep them, first run:
  ```sql
  ALTER TABLE audio_metadata ALTER COLUMN "createdAt" TYPE timestamptz USING "createdAt" AT TIME ZONE 'UTC';
  ```

---

## Further documentation

- [docs/system-guide.pdf](docs/system-guide.pdf): how the whole system works (contract, API, storage, signatures, dashboard, worker), then every change with the reasons, for beginners.
- [docs/blockchain.pdf](docs/blockchain.pdf): how the blockchain part works, with the code explained, gas measurements and failure cases. It describes the state before the dashboard endpoints were added.
- [docs/design-b-verdict-first.png](docs/design-b-verdict-first.png): the design the dashboard follows.
- [docs/CHANGES.md](docs/CHANGES.md): every change made between 20 and 29 November 2026, with the reasons, tests and open items.
- [BLOCKCHAIN/README.md](BLOCKCHAIN/README.md): the contract and running the local chain.
- [docs/model-guide.pdf](docs/model-guide.pdf): how the audio model works, its code and every change to it, for beginners.
- [AI/ai-worker/EXPERIMENTS.md](AI/ai-worker/EXPERIMENTS.md): all model experiments with data, methods, results and limits.
- [AI/ai-worker/article/REPORT.md](AI/ai-worker/article/REPORT.md): additional measurements for the article: smallest changes, places, other effect programs, attacks on the registry.
- [CLAUDE.md](CLAUDE.md): rules for code, the API, tests and commits.

---

## Team

Arseni Mokhau · Kateryna Dryzhakova · (add remaining team members here)

Gdańsk University of Technology, 2026

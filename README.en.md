# 🎵 Audio-VIPS: Who changed my mix?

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

**Registering an original** writes its hash to the chain. A chain write takes blocks to settle, so the API never waits for it: the song is saved as `PENDING`, and a background job sends all waiting songs in one `registerBatch` transaction every few seconds and marks them `CONFIRMED` once enough blocks are on top.

The **dashboard** shows the chain status, totals, both forms and the latest results, and refreshes itself while something is still in progress.

```text
 Browser (dashboard :3001)
        │ HTTP
        ▼
 NestJS API (:3000) ──── PostgreSQL (songs, audio_metadata)
   │        │   ▲
   │        │   └── webhook with the AI result
   │        ▼
   │     Redis queue ──► Python AI worker (:8000)
   │
   └── JSON-RPC ──► Hardhat node (:8545) with the AudioRegistry contract
```

---

## Tech stack

- **Frontend:** Next.js 16 (React 19), TypeScript, Tailwind CSS 4, TanStack Query, Vitest
- **Backend API:** NestJS 11, TypeScript, TypeORM, Bull, ethers 6, Jest
- **AI worker:** Python 3.14, FastAPI, PyTorch, torchaudio, librosa, pytest, ruff
- **Database and queue:** PostgreSQL 15, Redis 7
- **Blockchain:** Solidity 0.8.28, Hardhat 3, mocha and chai
- **Infrastructure:** Docker Compose

---

## Project structure

```text
/
├── API/
│   ├── docker-compose.yml   # PostgreSQL, Redis, local chain and its deploy job
│   └── main-api/            # NestJS API: uploads, songs, verifications, blockchain, webhooks
├── AI/
│   └── ai-worker/           # FastAPI worker: queue consumer, model, training scripts
├── BLOCKCHAIN/              # Hardhat project: AudioRegistry contract, tests, deploy script
├── FRONTEND/
│   └── frontend/            # Next.js dashboard (src/app, src/api, src/components, src/lib)
├── docs/
│   └── blockchain.pdf       # How the blockchain part works, with the code explained
└── CLAUDE.md                # Project rules for code, API, tests and commits
```

---

## Prerequisites

- **Node.js 22.13 or newer** (developed with Node 24). Hardhat 3 refuses to start on older versions.
- **Python 3.14** for the AI worker.
- **Docker Desktop** for PostgreSQL, Redis and, optionally, the chain.
- **FFmpeg** on your `PATH`, only for training: `prepare_musdb.py` uses it to convert MUSDB18. The worker itself decodes audio with `soundfile`, so uploads must be in a format it reads, such as WAV, FLAC or MP3.
- **Trained model weights** at `AI/ai-worker/weights/mixauditor.pt`. Weight files are not in Git; train them (see [AI worker](#ai-worker)) or get the file from a teammate. Without them every analysis ends as `failed` with the reason.

---

## Quick start

Run each block in its own terminal, from the repository root.

```bash
# 1. PostgreSQL, Redis, the local chain and the contract deployment
cd API
docker compose up -d postgres redis blockchain blockchain-deploy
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
pip install fastapi uvicorn redis requests torch torchaudio librosa soundfile numpy
uvicorn main:app --port 8000
```

```bash
# 4. The dashboard on http://localhost:3001
cd FRONTEND/frontend
npm install
npm run dev
```

Open http://localhost:3001. The badge in the top right should say **Chain online**. Register a file under *Register an original*; after about 20–30 seconds it is `Confirmed`. Verifying the same file then shows **Registered original** and, a moment later, the AI result.

To fill the registry with many songs at once:

```bash
cd API/main-api
npm run register:folder -- "path/to/folder" "Optional Artist"
```

---

## The parts in detail

### Blockchain

`BLOCKCHAIN/` is a Hardhat 3 project with one contract, `AudioRegistry`. It stores, for each SHA-256 hash, when it was registered and by which account. Only the backend's wallet (the *registrar*) can register; anyone can read for free. `registerBatch` skips hashes that are already registered, so a batch can be sent again safely after a timeout.

The local chain mines **one block every 12 seconds** on purpose, like Ethereum, so the slow-write design is exercised every day. `BLOCK_TIME=0` mines instantly.

```bash
# Console instead of Docker
cd BLOCKCHAIN
npm install
npm run node                # terminal 1: chain on http://127.0.0.1:8545 (chain id 31337)
npm run deploy:localhost    # terminal 2: writes deployments/localhost.json
```

The deploy step writes `BLOCKCHAIN/deployments/localhost.json` (address, chain id, ABI); the API reads this file and picks up a new deployment without a restart. The chain lives in memory: restarting it wipes every block, and `docker compose up -d` runs the deploy job again. More in [BLOCKCHAIN/README.md](BLOCKCHAIN/README.md) and [docs/blockchain.pdf](docs/blockchain.pdf).

### API

`API/main-api/` is a NestJS application on port 3000 (`PORT` to change it).

- `songs` module: registering originals, the background batcher that moves them onto the chain, and the song list.
- `audio` module: uploads, verifications, the queue for the AI worker and the webhook for its results.
- `blockchain` module: the only code that talks to the chain, through ethers.

TypeORM creates and updates the tables itself (`synchronize: true`, development only). The database and Redis connection settings are currently fixed in `src/app.module.ts` and match `API/docker-compose.yml`.

### AI worker

`AI/ai-worker/` is a FastAPI app that reads jobs from the Redis queue `bull:audio-analysis`, analyses the file and posts the result to `POST /audio/webhook/ai-result`.

The model (`model.py`) classifies 3-second segments into `original`, `time_stretch` and `pitch_shift`. The manipulation score of a file is 1 minus the average probability of `original` over up to 20 segments; above 0.5 the file counts as edited.

When the analysis fails (missing weights, a file that cannot be decoded), the worker still reports it, and the upload ends as `failed` with the reason instead of waiting forever.

Training the model:

```bash
cd AI/ai-worker
python prepare_musdb.py path/to/musdb18 data/music      # convert MUSDB18 mixtures to WAV (needs FFmpeg)
python train.py --data data/music --epochs 15           # writes weights/mixauditor.pt
python make_examples.py data/music examples             # optional: example edited clips to try
```

### Frontend

`FRONTEND/frontend/` is a Next.js dashboard on port 3001:

- a header with the chain status (online, current block, contract)
- totals: registered originals, songs on their way, failed registrations, verifications and how many look edited
- **Verify a file**: the blockchain result and the AI result, updated live
- **Register an original**: progress from Pending through Submitted to Confirmed, with the block number
- tables of the recent verifications and the registered songs

It refreshes quickly while something is in progress and slowly otherwise. If the AI has not answered after 2 minutes, it says so and asks whether the worker is running. It works down to 360 px wide and follows the system's light or dark mode.

---

## API reference

| Endpoint | What it does |
|---|---|
| `POST /api/songs` (multipart: `file`, `title`, optional `artist`) | Registers an original. Saved as `PENDING`; 201 with `Location`, or 200 with the existing song if the same file was registered before. |
| `GET /api/songs` | Newest songs (`?limit`, default 50, max 200) and `counts` of songs in each status. |
| `GET /api/songs/:id` | One song: `PENDING` → `SUBMITTED` (transaction sent) → `CONFIRMED` (with `blockNumber`, `registeredAt`), or `FAILED` after the last attempt. |
| `POST /api/verifications` (multipart: `file`) | Checks a file against the chain and queues the AI analysis. 201 with `Location`. |
| `GET /api/verifications` | Newest verifications (`?limit`, default 20, max 100) with `total` and `manipulated` counts. |
| `GET /api/verifications/:id` | One verification: `blockchain.match`, the matched song, and `ai.status` (`PENDING`, `COMPLETED`, or `FAILED` with `ai.error`). |
| `GET /api/blockchain` | Whether the chain answers, the current block and whether the contract is deployed. Always 200. |
| `POST /audio/verify`, `GET /audio/status/:id` | Older verify routes, same flow as `/api/verifications`. |
| `POST /audio/webhook/ai-result` | Used by the AI worker: `completed` with `score` and `isManipulated`, or `failed` with `error`. |

Values of `blockchain.match`:

| Value | Meaning |
|---|---|
| `REGISTERED` | This exact file is registered and the chain confirms it. |
| `PENDING` | The file is registered but not on the chain yet. |
| `NOT_REGISTERED` | No registered original has exactly this file. |
| `CHAIN_MISMATCH` | The database says the file is registered, but the chain does not know it (usually the chain was wiped). |
| `CHAIN_UNAVAILABLE` | The chain could not be reached to confirm it. |

Errors are JSON with `statusCode` and `message`. Invalid input gives 400, an unknown id 404.

---

## Configuration

All settings are optional for local use.

| Variable | Used by | Default | Meaning |
|---|---|---|---|
| `PORT` | API | `3000` | API port. |
| `BLOCKCHAIN_RPC_URL` | API | `http://127.0.0.1:8545` | Chain node. |
| `BLOCKCHAIN_DEPLOYMENT_FILE` | API | `../../BLOCKCHAIN/deployments/localhost.json` | Deployment file, relative to `API/main-api`. Reloaded when it changes. |
| `BLOCKCHAIN_PRIVATE_KEY` | API | Hardhat test account #0, chain 31337 only | Registrar wallet. Required on any other chain. |
| `BLOCKCHAIN_CONFIRMATIONS` | API | `2` | Blocks needed before a song is `CONFIRMED`. |
| `BLOCKCHAIN_BATCH_INTERVAL_MS` | API | `5000` | How often waiting songs are sent. |
| `BLOCKCHAIN_BATCH_SIZE` | API | `100` | Maximum songs per transaction. |
| `BLOCKCHAIN_SUBMIT_TIMEOUT_MS` | API | `120000` | A transaction not mined in this time is sent again. |
| `BLOCKCHAIN_MAX_ATTEMPTS` | API | `3` | Attempts before a song is `FAILED`. |
| `BLOCKCHAIN_READ_TIMEOUT_MS` | API | `3000` | Timeout for chain reads. |
| `BLOCK_TIME` | chain | `12` | Seconds between blocks. `0` mines instantly. |
| `RPC_URL` | deploy script | `http://127.0.0.1:8545` | Node the deploy script connects to. |
| `REGISTRAR_ADDRESS` | deploy script | deployer (account #0) | Account allowed to register hashes. |
| `NEXT_PUBLIC_API_URL` | dashboard | `http://localhost:3000` | API address. Fixed at build time. |

---

## Tests and checks

| Part | Commands | What runs |
|---|---|---|
| Blockchain | `cd BLOCKCHAIN` · `npm test` · `npm run typecheck` | 7 contract tests |
| API | `cd API/main-api` · `npx jest` · `npm run build` | 36 unit tests |
| AI worker | `cd AI/ai-worker` · `pip install -r requirements-dev.txt` · `python -m pytest` · `python -m ruff check webhook.py tests` | 3 webhook tests |
| Frontend | `cd FRONTEND/frontend` · `npm test` · `npm run typecheck` · `npm run lint` · `npm run build` | 15 unit tests |

Run the frontend tests from PowerShell or cmd. From Git Bash the lower-case drive letter in the path makes Vitest load itself twice and fail.

---

## Known limitations

- **Exact copies only on the chain.** The fingerprint is the SHA-256 of the file bytes, so re-encoding or trimming gives a different hash. Recognising edited versions is the AI's job.
- **The AI covers two edits.** The model knows time-stretching and pitch-shifting only.
- **The local chain forgets.** It lives in memory. After a restart, songs registered earlier show up as `CHAIN_MISMATCH` until they are registered again.
- **Shared test account.** The deployer and the registrar are both Hardhat test account #0, whose key is public. Use a separate key for anything real.
- **Not everything runs in Docker yet.** Only PostgreSQL, Redis and the chain do; the API, the worker and the dashboard run in consoles, and the database settings are fixed in code.
- **No `requirements.txt` for the worker yet.** Its packages are listed in [Quick start](#quick-start).
- **Error format.** Errors use NestJS's default JSON, not ProblemDetails; that is planned with the C# backend.
- **Existing databases.** `audio_metadata.createdAt` became `timestamptz`. TypeORM re-creates the column on the next start and resets old upload times; to keep them, first run:
  ```sql
  ALTER TABLE audio_metadata ALTER COLUMN "createdAt" TYPE timestamptz USING "createdAt" AT TIME ZONE 'UTC';
  ```

---

## Further documentation

- [docs/blockchain.pdf](docs/blockchain.pdf): how the blockchain part works, with the code explained, gas measurements and failure cases. It describes the state before the dashboard endpoints were added.
- [BLOCKCHAIN/README.md](BLOCKCHAIN/README.md): the contract and running the local chain.
- [CLAUDE.md](CLAUDE.md): rules for code, the API, tests and commits.

---

## Team

Arseni Mokhau · Kateryna Dryzhakova · (add remaining team members here)

Gdańsk University of Technology, 2026

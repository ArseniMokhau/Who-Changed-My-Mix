# 🎵 Audio-VIPS: Who changed my mix?
**Blockchain + AI for auditing song versions**

![Next.js](https://img.shields.io/badge/Next.js-black?style=flat&logo=next.js)
![NestJS](https://img.shields.io/badge/NestJS-E0234E?style=flat&logo=nestjs&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat&logo=pytorch&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat&logo=redis&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?style=flat&logo=postgresql&logoColor=white)
![Solidity](https://img.shields.io/badge/Solidity-363636?style=flat&logo=solidity&logoColor=white)

A dual-module distributed system designed to verify the authenticity of audio files and protect intellectual property in the music industry. The system detects unauthorized manipulations (such as time-stretching, pitch-shifting, and AI voice cloning) using Deep Learning, while securing the original cryptographic fingerprints of songs on the Blockchain.

Developed as a Team Research Project at the Gdańsk University of Technology.

---

## 🧠 Core Architecture

The system operates on a fully asynchronous, event-driven architecture to handle heavy audio processing without blocking the main server thread.

1. **The Fast Path (Blockchain Verification):** The API generates a lightweight cryptographic Hash of the uploaded audio file and queries the smart contract to verify its original registration.
2. **The Heavy Path (AI Analysis):** The API drops the audio job into a Redis Queue. An isolated Python worker picks up the job, converts the audio into a Mel Spectrogram, and passes it through a Convolutional Neural Network (CNN) to detect visual artifacts left by unauthorized editing. 

Results are combined and sent back to the Next.js frontend via an automated polling mechanism.

---

## 🛠 Tech Stack

* **Frontend:** Next.js (React), TypeScript, Tailwind CSS
* **Backend API:** Node.js, NestJS, TypeScript, TypeORM
* **AI Worker:** Python, FastAPI, PyTorch, Torchaudio
* **Database & Queues:** PostgreSQL, Redis (BullMQ)
* **Blockchain:** Solidity, Hardhat

---

## 📂 Project Structure

```text
/
├── frontend/          # Next.js web application
├── main-api/          # NestJS central hub (HTTP handling, Database, Webhooks)
├── ai-worker/         # Python/FastAPI service for PyTorch audio analysis
└── contracts/         # Hardhat environment for Solidity smart contracts
```

🚀 Local Development Setup
Because this project spans multiple environments, you will need several dependencies installed globally on your machine before running the system.

Prerequisites
Node.js (v18+)

Python (v3.10+)

PostgreSQL (Running locally or via Docker)

Redis (Running locally or via Docker)

FFmpeg (CRITICAL: Must be installed and added to your system PATH for Torchaudio to decode audio files).

1. Database & Queue
Ensure your local PostgreSQL and Redis instances are running. Create a new database in PostgreSQL named audio_vips (or update your .env to match your DB name).

2. Main API (NestJS)
Bash
cd main-api
npm install
# Configure your .env file with DB and Redis credentials
npm run start:dev
The API will run on http://localhost:3000

3. AI Worker (Python)
Bash
cd ai-worker
python -m venv .venv

# Activate the virtual environment
# Windows: .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
The Worker will run on http://localhost:8000 and immediately start listening to the Redis queue.

Worker tests and lint:
pip install -r requirements-dev.txt
python -m pytest
python -m ruff check webhook.py tests

4. Frontend (Next.js)
Bash
cd FRONTEND/frontend
npm install
npm run dev
The Dashboard will run on http://localhost:3001. It shows the chain status, totals, a form to verify a file, a form to register an original, the recent verifications and the registered songs, and refreshes itself while something is in progress. It talks to the API at `NEXT_PUBLIC_API_URL` (default `http://localhost:3000`).

Frontend checks: `npm test` (Vitest), `npm run typecheck`, `npm run lint`, `npm run build`. Run `npm test` from PowerShell or cmd: from Git Bash the lower-case drive letter in the path makes Vitest load itself twice and fail.

5. Blockchain (Hardhat)
Bash
cd BLOCKCHAIN
npm install
npm run node               # local chain on http://127.0.0.1:8545, one block every 12 s
npm run deploy:localhost   # in a second terminal: deploys AudioRegistry
Or with Docker: cd API && docker compose up -d blockchain blockchain-deploy
Details in BLOCKCHAIN/README.md. How it all works, with the code explained: docs/blockchain.pdf.

⛓ Registering originals
The API keeps the registered songs in the `songs` table, a fast index of the chain. Writing to a chain takes blocks, so registration runs in the background: every few seconds the API sends all waiting songs in one `registerBatch` transaction and marks them confirmed once enough blocks are on top.

| Endpoint | What it does |
|---|---|
| `POST /api/songs` (multipart: `file`, `title`, optional `artist`) | Saves the song as `PENDING`. 201 with `Location`, or 200 if the same file was registered before. |
| `GET /api/songs` | Newest songs (`?limit`, default 50, max 200) and `counts` of songs in each status. |
| `GET /api/songs/:id` | Status: `PENDING` → `SUBMITTED` (tx sent) → `CONFIRMED` (with `blockNumber`, `registeredAt`), or `FAILED` after the last attempt. |
| `POST /api/verifications` (multipart: `file`) | Checks the file against the chain and queues the AI analysis. 201 with `Location`. |
| `GET /api/verifications` | Newest verifications (`?limit`, default 20, max 100) with `total` and `manipulated` counts. |
| `GET /api/verifications/:id` | One verification: `blockchain.match`, the matched song, and `ai.status` (`PENDING`, `COMPLETED` or `FAILED` with `ai.error`). |
| `GET /api/blockchain` | Whether the chain answers, the current block and whether the contract is deployed. Always 200. |
| `POST /audio/verify`, `GET /audio/status/:id` | The older verify routes; same flow as `/api/verifications`. |

Values of `blockchain.match`:
- `REGISTERED`: the exact file is registered and the chain confirms it.
- `PENDING`: the file is registered but not on the chain yet.
- `NOT_REGISTERED`: the file is unknown.
- `CHAIN_MISMATCH`: the database says the file is registered, but the chain does not know it (usually the chain was wiped).
- `CHAIN_UNAVAILABLE`: the chain could not be asked.

Register a whole folder of songs (the file name becomes the title):
Bash
cd API/main-api
npm run register:folder -- "path/to/folder" "Optional Artist"

Settings (environment variables, all optional for local use):

| Variable | Default | Meaning |
|---|---|---|
| `BLOCKCHAIN_RPC_URL` | `http://127.0.0.1:8545` | Chain node. |
| `BLOCKCHAIN_DEPLOYMENT_FILE` | `../../BLOCKCHAIN/deployments/localhost.json` | Written by the deploy step. It is reloaded when it changes. |
| `BLOCKCHAIN_PRIVATE_KEY` | Hardhat test account #0 on chain 31337 | Registrar wallet. Required on any other chain. |
| `BLOCKCHAIN_CONFIRMATIONS` | `2` | Blocks needed before a song is `CONFIRMED`. |
| `BLOCKCHAIN_BATCH_INTERVAL_MS` | `5000` | How often waiting songs are sent. |
| `BLOCKCHAIN_BATCH_SIZE` | `100` | Maximum songs per transaction. |
| `BLOCKCHAIN_SUBMIT_TIMEOUT_MS` | `120000` | A transaction not mined in this time is sent again. |
| `BLOCKCHAIN_MAX_ATTEMPTS` | `3` | Attempts before a song is `FAILED`. |
| `BLOCKCHAIN_READ_TIMEOUT_MS` | `3000` | Timeout for chain reads. |

Known limitation: the local chain lives in memory. After it is wiped, songs registered earlier show up as `CHAIN_MISMATCH` until they are registered again.

🧪 How it Works
Open the frontend and upload an audio file (.wav or .mp3).

The UI will switch to a polling state: AI is Analyzing....

Check your Python terminal—you will see the AI Worker pick up the file, generate the Mel Spectrogram, and calculate the manipulation score.

The Python worker fires a Webhook back to NestJS, also when the analysis fails (for example missing model weights or a file that cannot be decoded).

NestJS updates PostgreSQL: status `completed` with the score, or `failed` with the reason in `aiError`.

The frontend loop detects the final status and displays the validation report or the failure reason.

👥 Team
Arseni Mokhau * Kateryna Dryzhakova * (Add remaining team members here)

Gdańsk University of Technology, 2026



cd API && docker-compose up -d
cd API/main-api && npm run start:dev
cd frontend/frontend && npm run dev
cd ai/ai-worker && .venv\Scripts\activate && uvicorn main:app --reload
# Blockchain: AudioRegistry

A local test blockchain (Hardhat 3) with one contract, `AudioRegistry`, that stores the
SHA-256 hash of each original song. The chain is the source of truth for "this exact file
was registered, at this time, by this account". It also stores **versions** of a track (stems,
mixes, masters) with their parents, signed by their authors. Song details (title, artist) stay in the
backend database, which also keeps an index of the hashes for fast lookups.

For a full walkthrough of the contract and the backend code that uses it, see
[docs/blockchain.pdf](../docs/blockchain.pdf).

## Contract

| Function | Who | What it does |
|---|---|---|
| `registerBatch(bytes32[] hashes)` | registrar only | Registers many hashes in one transaction. Already registered hashes are skipped, so a batch can be resubmitted safely. Returns how many were new. |
| `isRegistered(bytes32 hash)` | anyone, free | `true` if the hash is registered. |
| `getRecord(bytes32 hash)` | anyone, free | `(registeredAt, registrant)`. `(0, 0x0)` if not registered. |
| event `SongRegistered(hash, registrant, registeredAt)` | | One per newly registered hash. Lets a backend rebuild its index from the chain. |
| `registerVersions(Version[] versions, bytes[] signatures)` | registrar only | Registers signed versions. Registered ones are skipped. A version with a wrong signature or an unknown parent is left out with an event, and the others go on. |
| `getVersion(bytes32 hash)` | anyone, free | `(registeredAt, author, metadataHash, parents)`. All zero if not registered. |
| event `VersionRegistered(hash, author, metadataHash, parents, registeredAt)` | | One per new version. |
| event `VersionRejected(hash, reason)` | | 0 = zero hash, 1 = unknown parent, 2 = wrong signature. |

The registrar is the backend's wallet, set once at deployment.

## Who made a version

The backend sends the transaction and pays for it, but it cannot invent an author. The author's
wallet signs four fields (EIP-712): the file hash, the hashes of the parents, the hash of the
metadata and the author's address. The contract recovers the signer and compares it with the author.
If any field changes after signing, the signature no longer fits. The signature is also tied to this
contract and chain. Only ordinary wallets are supported, not wallets that are contracts themselves.

The signature check comes from OpenZeppelin Contracts (`EIP712`, `ECDSA`), because this code is
audited and easy to get wrong by hand.

## A slow chain on purpose

On a real chain a write takes one or more blocks (Ethereum: ~12 s per block). The local node
copies that: it mines a block every `BLOCK_TIME` seconds (default `12`). Reads are instant.
Set `BLOCK_TIME=0` to mine every transaction immediately. Tests always mine instantly.

## Run in the console

```bash
cd BLOCKCHAIN
npm install
npm run node               # terminal 1: chain at http://127.0.0.1:8545 (chain id 31337)
npm run deploy:localhost   # terminal 2: deploys and writes deployments/localhost.json
```

With PowerShell, set a different block time with `$env:BLOCK_TIME=2; npm run node`.

## Run in Docker

```bash
cd API
docker compose up -d blockchain blockchain-deploy
```

`blockchain-deploy` waits until the node is healthy, deploys, writes
`BLOCKCHAIN/deployments/localhost.json` on the host and exits.

It can run again at any time, as every `docker compose up` does. When the contract in the file is still on
the chain, with the same code and registrar, it is kept, because a new contract would be empty.

## The deployment file

`deployments/localhost.json` holds `address`, `chainId`, `registrar`, `deployBlock` and the
`abi`. A backend reads this file instead of hardcoding the address, so it works the same from
NestJS (ethers) or C# (Nethereum). The file is generated, so it is not committed.

The chain lives in memory. **Restarting the node wipes it**, so deploy again afterwards
(`docker compose up -d` reruns the deploy job). On a fresh chain the contract always lands at
`0x5FbDB2315678afecb367f032d93F642f64180aa3`.

## Test accounts

The node starts with 20 funded accounts from Hardhat's public test mnemonic. The deployer and
default registrar is account #0, `0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266`. Its private key
is printed by `npm run node`. These keys are public: never use them on a real network.

## Checks

```bash
npm run build       # compile the contract
npm test            # contract tests (mocha + chai)
npm run typecheck   # TypeScript check of config, script and tests
```

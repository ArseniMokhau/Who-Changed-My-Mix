// Measures what registering costs, on an in-process chain: npm run gas
// Batches are as large as the API makes them: a version and each of its parents count as one, together at most 100.
import type { Contract } from "ethers";
import { network } from "hardhat";

const { ethers } = await network.create();

const MAX_BATCH = 100;
const BATCHES = [1, 5, 10, 20, 50, 100];
const PARENTS = [0, 1, 2, 4];
const TYPES = {
  Version: [
    { name: "fileHash", type: "bytes32" },
    { name: "parents", type: "bytes32[]" },
    { name: "metadataHash", type: "bytes32" },
    { name: "author", type: "address" },
  ],
};

const [registrar, author] = await ethers.getSigners();
const registry: Contract = await ethers.deployContract("AudioRegistry", [registrar.address]);
const { chainId } = await ethers.provider.getNetwork();
const domain = { name: "AudioRegistry", version: "1", chainId, verifyingContract: await registry.getAddress() };

// Hashes have to look random: a zero byte in the data of a transaction is cheaper than another one.
let count = 0;
const newHash = () => ethers.sha256(ethers.toUtf8Bytes(`gas ${count++}`));

async function registerVersions(parents: string[][]): Promise<{ gas: bigint; hashes: string[] }> {
  const versions = parents.map((of) => ({
    fileHash: newHash(),
    parents: of,
    metadataHash: newHash(),
    author: author.address,
  }));
  const signatures = await Promise.all(versions.map((v) => author.signTypedData(domain, TYPES, v)));
  const added = await registry.registerVersions.staticCall(versions, signatures);
  if (added !== BigInt(versions.length)) throw new Error(`Only ${added} of ${versions.length} versions were accepted.`);
  const receipt = await (await registry.registerVersions(versions, signatures)).wait();
  return { gas: receipt.gasUsed, hashes: versions.map((v) => v.fileHash) };
}

async function registerSongs(size: number): Promise<bigint> {
  const receipt = await (await registry.registerBatch(Array.from({ length: size }, newHash))).wait();
  return receipt.gasUsed;
}

const each = (gas: bigint, size: number) => Math.round(Number(gas) / size);
const deployment = await registry.deploymentTransaction()!.wait();
console.log("what,parents,batch,gas_total,gas_each");
console.log(`deployment,,1,${deployment!.gasUsed},${deployment!.gasUsed}`);
for (const size of BATCHES) {
  const gas = await registerSongs(size);
  console.log(`song,,${size},${gas},${each(gas, size)}`);
}
const { hashes: known } = await registerVersions(PARENTS.map(() => []));
for (const parents of PARENTS) {
  for (const size of BATCHES.filter((n) => n * (1 + parents) <= MAX_BATCH)) {
    const { gas } = await registerVersions(Array.from({ length: size }, () => known.slice(0, parents)));
    console.log(`version,${parents},${size},${gas},${each(gas, size)}`);
  }
}

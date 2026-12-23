import { expect } from "chai";
import type { Contract, Signer } from "ethers";
import { network } from "hardhat";

const { ethers } = await network.create();

const hashOf = (text: string) => ethers.sha256(ethers.toUtf8Bytes(text));

const VERSION_TYPES = {
  Version: [
    { name: "fileHash", type: "bytes32" },
    { name: "parents", type: "bytes32[]" },
    { name: "metadataHash", type: "bytes32" },
    { name: "author", type: "address" },
  ],
};
const REJECTION = { zeroFileHash: 0n, unknownParent: 1n, wrongSignature: 2n };

interface Version {
  fileHash: string;
  parents: string[];
  metadataHash: string;
  author: string;
}

async function deployRegistry() {
  const [registrar, anna, piotr] = await ethers.getSigners();
  const registry = await ethers.deployContract("AudioRegistry", [registrar.address]);
  const { chainId } = await ethers.provider.getNetwork();
  const domain = { name: "AudioRegistry", version: "1", chainId, verifyingContract: await registry.getAddress() };
  const sign = (version: Version, signer: Signer) => signer.signTypedData(domain, VERSION_TYPES, version);
  return { registry, anna, piotr, domain, sign };
}

function makeVersion(name: string, author: string, parents: string[] = []): Version {
  return { fileHash: hashOf(name), parents: parents.map(hashOf), metadataHash: hashOf(`${name}.json`), author };
}

describe("AudioRegistry versions", function () {
  it("stores the author, the metadata hash and the time of a signed version", async function () {
    const { registry, anna, sign } = await deployRegistry();
    const drums = makeVersion("drums", anna.address);

    const tx = await registry.registerVersions([drums], [await sign(drums, anna)]);
    const block = await ethers.provider.getBlock((await tx.wait())!.blockNumber);

    await expect(tx)
      .to.emit(registry, "VersionRegistered")
      .withArgs(drums.fileHash, anna.address, drums.metadataHash, [], block!.timestamp);
    expect(await registry.getVersion(drums.fileHash)).to.deep.equal([
      BigInt(block!.timestamp),
      anna.address,
      drums.metadataHash,
      [],
    ]);
  });

  it("keeps the parents of a mix, also when they come earlier in the same batch", async function () {
    const { registry, anna, piotr, sign } = await deployRegistry();
    const drums = makeVersion("drums", anna.address);
    const bass = makeVersion("bass", piotr.address);
    const mix = makeVersion("mix", anna.address, ["drums", "bass"]);

    await registry.registerVersions(
      [drums, bass, mix],
      [await sign(drums, anna), await sign(bass, piotr), await sign(mix, anna)],
    );

    const record = await registry.getVersion(mix.fileHash);
    expect(record.parents).to.deep.equal([drums.fileHash, bass.fileHash]);
    expect((await registry.getVersion(bass.fileHash)).author).to.equal(piotr.address);
  });

  it("rejects a version signed by somebody else and still registers the others", async function () {
    const { registry, anna, piotr, sign } = await deployRegistry();
    const forged = makeVersion("forged", anna.address);
    const honest = makeVersion("honest", piotr.address);

    const tx = await registry.registerVersions([forged, honest], [await sign(forged, piotr), await sign(honest, piotr)]);

    await expect(tx).to.emit(registry, "VersionRejected").withArgs(forged.fileHash, REJECTION.wrongSignature);
    expect((await registry.getVersion(forged.fileHash)).registeredAt).to.equal(0n);
    expect((await registry.getVersion(honest.fileHash)).registeredAt).to.not.equal(0n);
  });

  for (const [field, change] of [
    ["file", { fileHash: hashOf("other") }],
    ["parents", { parents: [hashOf("drums")] }],
    ["metadata", { metadataHash: hashOf("other.json") }],
  ] as const) {
    it(`rejects a version whose ${field} changed after signing`, async function () {
      const { registry, anna, sign } = await deployRegistry();
      const drums = makeVersion("drums", anna.address);
      await registry.registerVersions([drums], [await sign(drums, anna)]);
      const mix = makeVersion("mix", anna.address);
      const changed = { ...mix, ...change };

      const tx = await registry.registerVersions([changed], [await sign(mix, anna)]);

      await expect(tx).to.emit(registry, "VersionRejected").withArgs(changed.fileHash, REJECTION.wrongSignature);
    });
  }

  it("rejects a signature made for another contract", async function () {
    const { registry, anna, domain } = await deployRegistry();
    const drums = makeVersion("drums", anna.address);
    const elsewhere = { ...domain, verifyingContract: anna.address };

    const tx = await registry.registerVersions([drums], [await anna.signTypedData(elsewhere, VERSION_TYPES, drums)]);

    await expect(tx).to.emit(registry, "VersionRejected").withArgs(drums.fileHash, REJECTION.wrongSignature);
  });

  it("rejects a malformed signature, an unknown parent and the zero hash", async function () {
    const { registry, anna, sign } = await deployRegistry();
    const drums = makeVersion("drums", anna.address);
    const orphan = makeVersion("orphan", anna.address, ["never registered"]);
    const empty = { ...drums, fileHash: ethers.ZeroHash };

    const tx = await registry.registerVersions(
      [drums, orphan, empty],
      ["0x1234", await sign(orphan, anna), await sign(empty, anna)],
    );

    await expect(tx).to.emit(registry, "VersionRejected").withArgs(drums.fileHash, REJECTION.wrongSignature);
    await expect(tx).to.emit(registry, "VersionRejected").withArgs(orphan.fileHash, REJECTION.unknownParent);
    await expect(tx).to.emit(registry, "VersionRejected").withArgs(ethers.ZeroHash, REJECTION.zeroFileHash);
  });

  it("skips a registered version, so nobody can take it over", async function () {
    const { registry, anna, piotr, sign } = await deployRegistry();
    const drums = makeVersion("drums", anna.address);
    await registry.registerVersions([drums], [await sign(drums, anna)]);
    const claimed = makeVersion("drums", piotr.address);

    const tx = await registry.registerVersions([claimed], [await sign(claimed, piotr)]);

    await expect(tx).to.not.emit(registry, "VersionRegistered");
    expect((await registry.getVersion(drums.fileHash)).author).to.equal(anna.address);
  });

  it("rejects strangers, empty batches and missing signatures", async function () {
    const { registry, anna, sign } = await deployRegistry();
    const drums = makeVersion("drums", anna.address);
    const asStranger = registry.connect(anna) as Contract;

    await expect(asStranger.registerVersions([drums], [await sign(drums, anna)]))
      .to.be.revertedWithCustomError(registry, "NotRegistrar")
      .withArgs(anna.address);
    await expect(registry.registerVersions([], [])).to.be.revertedWithCustomError(registry, "EmptyBatch");
    await expect(registry.registerVersions([drums], []))
      .to.be.revertedWithCustomError(registry, "LengthMismatch")
      .withArgs(1n, 0n);
  });
});

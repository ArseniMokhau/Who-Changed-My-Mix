import { expect } from "chai";
import type { Contract, Log } from "ethers";
import { network } from "hardhat";

const { ethers } = await network.create();

const hashOf = (text: string) => ethers.sha256(ethers.toUtf8Bytes(text));

async function deployRegistry() {
  const [registrar, stranger] = await ethers.getSigners();
  const registry = await ethers.deployContract("AudioRegistry", [registrar.address]);
  return { registry, registrar, stranger };
}

describe("AudioRegistry", function () {
  it("stores the registrar given at deployment", async function () {
    const { registry, registrar } = await deployRegistry();

    expect(await registry.registrar()).to.equal(registrar.address);
  });

  it("registers a batch of hashes and emits one event per hash", async function () {
    const { registry, registrar } = await deployRegistry();
    const hashes = [hashOf("song-a"), hashOf("song-b")];

    const tx = await registry.registerBatch(hashes);
    const block = await ethers.provider.getBlock((await tx.wait())!.blockNumber);

    await expect(tx)
      .to.emit(registry, "SongRegistered")
      .withArgs(hashes[0], registrar.address, block!.timestamp);
    await expect(tx)
      .to.emit(registry, "SongRegistered")
      .withArgs(hashes[1], registrar.address, block!.timestamp);
    expect(await registry.isRegistered(hashes[0])).to.equal(true);
    expect(await registry.getRecord(hashes[1])).to.deep.equal([
      BigInt(block!.timestamp),
      registrar.address,
    ]);
  });

  it("reports unknown hashes as not registered", async function () {
    const { registry } = await deployRegistry();
    const unknown = hashOf("never-registered");

    expect(await registry.isRegistered(unknown)).to.equal(false);
    expect(await registry.getRecord(unknown)).to.deep.equal([0n, ethers.ZeroAddress]);
  });

  it("skips already registered hashes so a batch can be resubmitted", async function () {
    const { registry } = await deployRegistry();
    const first = hashOf("song-a");
    await (await registry.registerBatch([first])).wait();
    const [originalTimestamp] = await registry.getRecord(first);

    const second = hashOf("song-b");
    const added = await registry.registerBatch.staticCall([first, second]);
    const receipt = await (await registry.registerBatch([first, second])).wait();

    expect(added).to.equal(1n);
    const emittedHashes = receipt!.logs.map((log: Log) => registry.interface.parseLog(log)!.args.fileHash);
    expect(emittedHashes).to.deep.equal([second]);
    const [timestampAfter] = await registry.getRecord(first);
    expect(timestampAfter).to.equal(originalTimestamp);
  });

  it("rejects callers other than the registrar", async function () {
    const { registry, stranger } = await deployRegistry();

    const asStranger = registry.connect(stranger) as Contract;

    await expect(asStranger.registerBatch([hashOf("song-a")]))
      .to.be.revertedWithCustomError(registry, "NotRegistrar")
      .withArgs(stranger.address);
  });

  it("rejects an empty batch", async function () {
    const { registry } = await deployRegistry();

    await expect(registry.registerBatch([])).to.be.revertedWithCustomError(registry, "EmptyBatch");
  });

  it("rejects the zero hash", async function () {
    const { registry } = await deployRegistry();

    await expect(registry.registerBatch([ethers.ZeroHash])).to.be.revertedWithCustomError(
      registry,
      "ZeroHash",
    );
  });
});

import { readFile } from "node:fs/promises";
import { expect } from "chai";
import { network } from "hardhat";
import { isStillDeployed } from "../scripts/existing-registry.js";
import type { Artifact } from "../scripts/existing-registry.js";

const { ethers } = await network.create();
const artifact = JSON.parse(
  await readFile("artifacts/contracts/AudioRegistry.sol/AudioRegistry.json", "utf8"),
) as Artifact;

async function deployed() {
  const [registrar, stranger] = await ethers.getSigners();
  const registry = await ethers.deployContract("AudioRegistry", [registrar.address]);
  const { chainId } = await ethers.provider.getNetwork();
  const deployment = { address: await registry.getAddress(), chainId: Number(chainId) };
  const check = (change: object = {}, by = registrar.address, compiled = artifact) =>
    isStillDeployed({ ...deployment, ...change }, compiled, by, ethers.provider);
  return { check, registrar, stranger };
}

describe("Deploying again", function () {
  it("keeps a contract that is still on the chain", async function () {
    const { check } = await deployed();
    expect(await check()).to.equal(true);
  });

  it("deploys when the chain was restarted and the address is empty", async function () {
    const { check, stranger } = await deployed();
    expect(await check({ address: stranger.address })).to.equal(false);
  });

  it("deploys when the contract was changed in the meantime", async function () {
    const { check, registrar } = await deployed();
    const changed = { ...artifact, deployedBytecode: artifact.deployedBytecode.replace(/^0x../, "0x00") };
    expect(await check({}, registrar.address, changed)).to.equal(false);
  });

  it("deploys for another registrar or another chain", async function () {
    const { check, stranger } = await deployed();
    expect(await check({}, stranger.address)).to.equal(false);
    expect(await check({ chainId: 1 })).to.equal(false);
  });
});

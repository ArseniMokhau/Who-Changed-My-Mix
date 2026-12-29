import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { network } from "hardhat";
import { isStillDeployed } from "./existing-registry.js";
import type { Artifact, Deployment } from "./existing-registry.js";

// Deploys AudioRegistry and writes everything a backend needs to talk to it
// (address, ABI, chain id) into a JSON file. Any backend (NestJS now, C# later)
// reads this file instead of hardcoding the address.
//
// `docker compose up` runs this every time. A contract that is still on the chain is kept:
// a new one would be empty, and every version registered in the old one would be lost.
const outputFile = path.resolve(process.env.DEPLOYMENT_FILE ?? "deployments/localhost.json");

const { ethers } = await network.create();
const [deployer] = await ethers.getSigners();
const registrarAddress = process.env.REGISTRAR_ADDRESS ?? deployer.address;

const artifact = JSON.parse(
  await readFile(path.resolve("artifacts/contracts/AudioRegistry.sol/AudioRegistry.json"), "utf8"),
) as Artifact;

/** Null when there is no usable file, as before the first deployment. */
async function readDeployment(): Promise<Deployment | null> {
  try {
    return JSON.parse(await readFile(outputFile, "utf8")) as Deployment;
  } catch {
    return null;
  }
}

async function deploy(): Promise<void> {
  console.log(`Deploying AudioRegistry (registrar ${registrarAddress})...`);
  console.log("Waiting for the transaction to be mined; on a slow chain this takes one block.");

  const registry = await ethers.deployContract("AudioRegistry", [registrarAddress]);
  await registry.waitForDeployment();
  const receipt = await registry.deploymentTransaction()!.wait();
  const { chainId } = await ethers.provider.getNetwork();

  const deployment = {
    contract: "AudioRegistry",
    address: await registry.getAddress(),
    chainId: Number(chainId),
    registrar: registrarAddress,
    deployBlock: receipt!.blockNumber,
    deployedAt: new Date().toISOString(),
    abi: artifact.abi,
  };

  await mkdir(path.dirname(outputFile), { recursive: true });
  await writeFile(outputFile, JSON.stringify(deployment, null, 2) + "\n");

  console.log(`AudioRegistry deployed at ${deployment.address} in block ${deployment.deployBlock}.`);
  console.log(`Deployment info written to ${outputFile}`);
}

const existing = await readDeployment();
if (existing && (await isStillDeployed(existing, artifact, registrarAddress, ethers.provider))) {
  console.log(`AudioRegistry is still at ${existing.address}. Nothing to deploy.`);
} else {
  await deploy();
}

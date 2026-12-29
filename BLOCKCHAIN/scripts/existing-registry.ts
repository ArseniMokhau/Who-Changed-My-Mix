import type { Provider } from "ethers";
import { Contract } from "ethers";

export interface Artifact {
  abi: unknown[];
  deployedBytecode: string;
  /** Where the compiler left room for values that are only known at deployment, such as the registrar. */
  immutableReferences: Record<string, { start: number; length: number }[]>;
}

export interface Deployment {
  address: string;
  chainId: number;
}

/** Code as hex with the values from deployment blanked out, so that two copies of one contract are equal. */
function withoutImmutables(code: string, { immutableReferences }: Artifact): string {
  const bytes = Buffer.from(code.slice(2), "hex");
  for (const { start, length } of Object.values(immutableReferences).flat()) {
    bytes.fill(0, start, start + length);
  }
  return bytes.toString("hex");
}

/** True when the chain still runs exactly this contract at the address in the deployment file. */
export async function isStillDeployed(
  deployment: Deployment,
  artifact: Artifact,
  registrar: string,
  provider: Provider,
): Promise<boolean> {
  const { chainId } = await provider.getNetwork();
  if (deployment.chainId !== Number(chainId)) return false;
  const code = await provider.getCode(deployment.address);
  if (code.length !== artifact.deployedBytecode.length) return false; // also when a restarted chain has nothing there
  if (withoutImmutables(code, artifact) !== withoutImmutables(artifact.deployedBytecode, artifact)) return false;
  const registry = new Contract(deployment.address, artifact.abi as string[], provider);
  return (await registry.registrar()) === registrar;
}

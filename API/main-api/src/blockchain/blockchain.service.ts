import { Inject, Injectable, Logger } from '@nestjs/common';
import {
  Contract,
  ContractTransactionResponse,
  InterfaceAbi,
  JsonRpcProvider,
  Network,
  Wallet,
} from 'ethers';
import { readFile, stat } from 'fs/promises';
import { BLOCKCHAIN_CONFIG } from './blockchain.config';
import type { BlockchainConfig } from './blockchain.config';

const HARDHAT_CHAIN_ID = 31337;
// Account #0 of Hardhat's public test mnemonic. Used only when talking to a local chain.
const HARDHAT_DEV_PRIVATE_KEY =
  '0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80';

interface Deployment {
  address: string;
  chainId: number;
  abi: InterfaceAbi;
}

interface Connection {
  provider: JsonRpcProvider;
  registry: Contract;
  address: string;
  chainId: number;
  /** Modification time of the deployment file this connection was built from. */
  fileVersion: number;
}

export interface ChainRecord {
  registeredAt: Date;
  registrant: string;
}

export interface MinedTransaction {
  blockNumber: number;
  succeeded: boolean;
}

export interface ChainStatus {
  reachable: boolean;
  chainId: number | null;
  contractAddress: string | null;
  contractDeployed: boolean;
  blockNumber: number | null;
  error: string | null;
}

/** Thin wrapper around the AudioRegistry contract. Every method throws if the chain is unreachable. */
@Injectable()
export class BlockchainService {
  private readonly logger = new Logger(BlockchainService.name);
  private connection?: Connection;

  constructor(
    @Inject(BLOCKCHAIN_CONFIG) private readonly config: BlockchainConfig,
  ) {}

  /** Free read. Returns null when the hash is not registered. */
  async getRecord(fileHash: string): Promise<ChainRecord | null> {
    const { registry } = await this.connect();
    const [registeredAt, registrant] = await this.withTimeout(
      registry.getFunction('getRecord').staticCall(fileHash) as Promise<
        [bigint, string]
      >,
    );
    if (registeredAt === 0n) {
      return null;
    }
    return { registeredAt: new Date(Number(registeredAt) * 1000), registrant };
  }

  /** Sends the transaction and returns its hash without waiting for it to be mined. */
  async submitBatch(fileHashes: string[]): Promise<string> {
    const { provider, registry, address } = await this.connect();
    // A call to an address without code "succeeds" and does nothing. On a fresh
    // chain it would also use the nonce the deployer expects, moving the contract
    // to another address. So only send once the contract is really there.
    if ((await this.withTimeout(provider.getCode(address))) === '0x') {
      throw new Error(
        `No contract at ${address} yet. Waiting for the deployment.`,
      );
    }
    const tx = (await registry.getFunction('registerBatch')(
      fileHashes,
    )) as ContractTransactionResponse;
    return tx.hash;
  }

  /** Returns null while the transaction is not mined yet. */
  async getMinedTransaction(txHash: string): Promise<MinedTransaction | null> {
    const { provider } = await this.connect();
    const receipt = await this.withTimeout(
      provider.getTransactionReceipt(txHash),
    );
    if (!receipt) {
      return null;
    }
    return {
      blockNumber: receipt.blockNumber,
      succeeded: receipt.status === 1,
    };
  }

  async getBlockNumber(): Promise<number> {
    const { provider } = await this.connect();
    return this.withTimeout(provider.getBlockNumber());
  }

  /** Never throws: an unreachable chain is reported in the result. */
  async getStatus(): Promise<ChainStatus> {
    try {
      const { provider, address, chainId } = await this.connect();
      const [blockNumber, code] = await Promise.all([
        this.withTimeout(provider.getBlockNumber()),
        this.withTimeout(provider.getCode(address)),
      ]);
      return {
        reachable: true,
        chainId,
        contractAddress: address,
        contractDeployed: code !== '0x',
        blockNumber,
        error: null,
      };
    } catch (error) {
      return {
        reachable: false,
        chainId: null,
        contractAddress: null,
        contractDeployed: false,
        blockNumber: null,
        error: (error as Error).message,
      };
    }
  }

  /** Reconnects whenever the deployment file changes, so a redeploy is picked up without a restart. */
  private async connect(): Promise<Connection> {
    let deployment: Deployment;
    let fileVersion: number;
    try {
      fileVersion = (await stat(this.config.deploymentFile)).mtimeMs;
      if (this.connection?.fileVersion === fileVersion) {
        return this.connection;
      }
      deployment = JSON.parse(
        await readFile(this.config.deploymentFile, 'utf8'),
      ) as Deployment;
    } catch {
      throw new Error(
        `No contract deployment at ${this.config.deploymentFile}. Deploy it first (see BLOCKCHAIN/README.md).`,
      );
    }

    const network = Network.from(deployment.chainId);
    const provider = new JsonRpcProvider(this.config.rpcUrl, network, {
      staticNetwork: network,
    });
    const wallet = new Wallet(this.privateKeyFor(deployment.chainId), provider);
    const registry = new Contract(deployment.address, deployment.abi, wallet);

    this.logger.log(
      `Using AudioRegistry ${deployment.address} on chain ${deployment.chainId} via ${this.config.rpcUrl}`,
    );
    this.connection?.provider.destroy();
    this.connection = {
      provider,
      registry,
      address: deployment.address,
      chainId: deployment.chainId,
      fileVersion,
    };
    return this.connection;
  }

  private privateKeyFor(chainId: number): string {
    if (this.config.privateKey) {
      return this.config.privateKey;
    }
    if (chainId === HARDHAT_CHAIN_ID) {
      return HARDHAT_DEV_PRIVATE_KEY;
    }
    throw new Error(`BLOCKCHAIN_PRIVATE_KEY must be set for chain ${chainId}.`);
  }

  private withTimeout<T>(promise: Promise<T>): Promise<T> {
    const ms = this.config.readTimeoutMs;
    let timer: NodeJS.Timeout | undefined;
    const timeout = new Promise<never>((_, reject) => {
      timer = setTimeout(
        () => reject(new Error(`Blockchain did not answer within ${ms} ms.`)),
        ms,
      );
    });
    return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
  }
}

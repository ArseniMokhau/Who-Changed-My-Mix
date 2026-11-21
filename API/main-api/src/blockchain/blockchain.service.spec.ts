import type { BlockchainConfig } from './blockchain.config';
import { BlockchainService } from './blockchain.service';

const config: BlockchainConfig = {
  rpcUrl: 'http://127.0.0.1:1',
  deploymentFile: 'does-not-exist/localhost.json',
  privateKey: undefined,
  confirmations: 2,
  batchIntervalMs: 5_000,
  batchSize: 100,
  submitTimeoutMs: 120_000,
  maxAttempts: 3,
  readTimeoutMs: 500,
};

describe('BlockchainService.getStatus', () => {
  it('reports the chain as unreachable, with the reason, when nothing is deployed', async () => {
    const status = await new BlockchainService(config).getStatus();

    expect(status).toEqual({
      reachable: false,
      chainId: null,
      contractAddress: null,
      contractDeployed: false,
      blockNumber: null,
      error: expect.stringContaining('No contract deployment') as unknown,
    });
  });
});

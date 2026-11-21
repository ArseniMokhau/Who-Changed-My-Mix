import { Controller, Get } from '@nestjs/common';
import { BlockchainService, ChainStatus } from './blockchain.service';

/** A single status resource, so the path is singular. */
@Controller('api/blockchain')
export class BlockchainController {
  constructor(private readonly blockchain: BlockchainService) {}

  /** Always 200: an unreachable chain is a normal state for the dashboard to show. */
  @Get()
  getStatus(): Promise<ChainStatus> {
    return this.blockchain.getStatus();
  }
}

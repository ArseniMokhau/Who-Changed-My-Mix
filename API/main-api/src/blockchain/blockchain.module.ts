import { Module } from '@nestjs/common';
import { BLOCKCHAIN_CONFIG, loadBlockchainConfig } from './blockchain.config';
import { BlockchainService } from './blockchain.service';

@Module({
  providers: [
    { provide: BLOCKCHAIN_CONFIG, useFactory: loadBlockchainConfig },
    BlockchainService,
  ],
  exports: [BLOCKCHAIN_CONFIG, BlockchainService],
})
export class BlockchainModule {}

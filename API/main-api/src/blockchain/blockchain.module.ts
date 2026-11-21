import { Module } from '@nestjs/common';
import { BLOCKCHAIN_CONFIG, loadBlockchainConfig } from './blockchain.config';
import { BlockchainController } from './blockchain.controller';
import { BlockchainService } from './blockchain.service';

@Module({
  controllers: [BlockchainController],
  providers: [
    { provide: BLOCKCHAIN_CONFIG, useFactory: loadBlockchainConfig },
    BlockchainService,
  ],
  exports: [BLOCKCHAIN_CONFIG, BlockchainService],
})
export class BlockchainModule {}

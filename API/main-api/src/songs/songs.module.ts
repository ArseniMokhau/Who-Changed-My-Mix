import { BullModule } from '@nestjs/bull';
import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { BlockchainModule } from '../blockchain/blockchain.module';
import { Song } from './song.entity';
import { SongRegistrationProcessor } from './song-registration.processor';
import {
  REGISTRATION_QUEUE,
  SongRegistrationService,
} from './song-registration.service';
import { SongsController } from './songs.controller';
import { SongsService } from './songs.service';

@Module({
  imports: [
    TypeOrmModule.forFeature([Song]),
    BullModule.registerQueue({ name: REGISTRATION_QUEUE }),
    BlockchainModule,
  ],
  controllers: [SongsController],
  providers: [SongsService, SongRegistrationService, SongRegistrationProcessor],
  exports: [SongsService],
})
export class SongsModule {}

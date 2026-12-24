import { BullModule } from '@nestjs/bull';
import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { BlockchainModule } from '../blockchain/blockchain.module';
import { StorageModule } from '../storage/storage.module';
import { IntegrityController } from './integrity.controller';
import { IntegrityService } from './integrity.service';
import { StandardCopyService } from './standard-copy.service';
import { Track } from './track.entity';
import { TracksController } from './tracks.controller';
import { TracksService } from './tracks.service';
import { Version } from './version.entity';
import { VersionRegistrationProcessor } from './version-registration.processor';
import {
  VERSION_QUEUE,
  VersionRegistrationService,
} from './version-registration.service';
import { VersionsController } from './versions.controller';
import { VersionsService } from './versions.service';

@Module({
  imports: [
    TypeOrmModule.forFeature([Track, Version]),
    BullModule.registerQueue({ name: VERSION_QUEUE }),
    BlockchainModule,
    StorageModule,
  ],
  controllers: [TracksController, VersionsController, IntegrityController],
  providers: [
    TracksService,
    VersionsService,
    StandardCopyService,
    IntegrityService,
    VersionRegistrationService,
    VersionRegistrationProcessor,
  ],
  exports: [VersionsService, StandardCopyService],
})
export class VersionsModule {}

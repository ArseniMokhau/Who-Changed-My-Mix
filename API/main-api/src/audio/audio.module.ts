// [Inference] src/audio/audio.module.ts
import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { BullModule } from '@nestjs/bull';
import { AudioController } from './audio.controller';
import { AUDIO_QUEUE, AudioService } from './audio.service';
import { VerificationsController } from './verifications.controller';
import { AudioMetadata } from './audio.entity';
import { SongsModule } from '../songs/songs.module';

@Module({
  imports: [
    TypeOrmModule.forFeature([AudioMetadata]),
    BullModule.registerQueue({
      name: AUDIO_QUEUE,
    }),
    SongsModule,
  ],
  controllers: [AudioController, VerificationsController],
  providers: [AudioService],
})
export class AudioModule {}

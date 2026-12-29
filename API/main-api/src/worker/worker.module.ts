import { BullModule } from '@nestjs/bull';
import { Module } from '@nestjs/common';
import { AUDIO_QUEUE } from '../audio/audio.service';
import { COMPARISON_QUEUE } from '../comparisons/comparisons.service';
import { WorkerController } from './worker.controller';
import { WorkerService } from './worker.service';

@Module({
  imports: [
    BullModule.registerQueue({ name: AUDIO_QUEUE }, { name: COMPARISON_QUEUE }),
  ],
  controllers: [WorkerController],
  providers: [WorkerService],
})
export class WorkerModule {}

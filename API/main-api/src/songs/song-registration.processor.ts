import { Process, Processor } from '@nestjs/bull';
import { Logger } from '@nestjs/common';
import {
  REGISTRATION_QUEUE,
  SongRegistrationService,
  TICK_JOB,
} from './song-registration.service';

@Processor(REGISTRATION_QUEUE)
export class SongRegistrationProcessor {
  private readonly logger = new Logger(SongRegistrationProcessor.name);
  private lastError: string | null = null;

  constructor(private readonly registration: SongRegistrationService) {}

  @Process(TICK_JOB)
  async handleTick() {
    try {
      await this.registration.tick();
      if (this.lastError) {
        this.logger.log('Blockchain registration is running again.');
        this.lastError = null;
      }
    } catch (error) {
      // Log each distinct problem once instead of on every tick.
      const message = (error as Error).message;
      if (message !== this.lastError) {
        this.logger.warn(`Blockchain registration paused: ${message}`);
        this.lastError = message;
      }
    }
  }
}

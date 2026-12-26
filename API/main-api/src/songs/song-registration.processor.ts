import { Process, Processor } from '@nestjs/bull';
import { TICK_JOB } from '../blockchain/registration-batcher';
import { TickRunner } from '../blockchain/tick-runner';
import {
  REGISTRATION_QUEUE,
  SongRegistrationService,
} from './song-registration.service';

@Processor(REGISTRATION_QUEUE)
export class SongRegistrationProcessor {
  private readonly runner: TickRunner;

  constructor(registration: SongRegistrationService) {
    this.runner = new TickRunner('Song registration', registration);
  }

  @Process(TICK_JOB)
  handleTick() {
    return this.runner.run();
  }
}

import { Process, Processor } from '@nestjs/bull';
import { TICK_JOB } from '../blockchain/registration-batcher';
import { TickRunner } from '../blockchain/tick-runner';
import {
  VERSION_QUEUE,
  VersionRegistrationService,
} from './version-registration.service';

@Processor(VERSION_QUEUE)
export class VersionRegistrationProcessor {
  private readonly runner: TickRunner;

  constructor(registration: VersionRegistrationService) {
    this.runner = new TickRunner('Version registration', registration);
  }

  @Process(TICK_JOB)
  handleTick() {
    return this.runner.run();
  }
}

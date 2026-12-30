import { Controller, Get } from '@nestjs/common';
import type { WorkerStatus } from './worker-rules';
import { WorkerService } from './worker.service';

/** A single status resource, so the path is singular. */
@Controller('api/worker')
export class WorkerController {
  constructor(private readonly worker: WorkerService) {}

  /** Always 200: a stopped worker is a normal state for the dashboard to show. */
  @Get()
  getStatus(): Promise<WorkerStatus> {
    return this.worker.getStatus();
  }
}

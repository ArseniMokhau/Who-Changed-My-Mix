import { Logger } from '@nestjs/common';

/** Runs the ticks of a batcher and logs each distinct problem once instead of on every tick. */
export class TickRunner {
  private readonly logger: Logger;
  private lastError: string | null = null;

  constructor(
    private readonly name: string,
    private readonly batcher: { tick(): Promise<void> },
  ) {
    this.logger = new Logger(name);
  }

  async run() {
    try {
      await this.batcher.tick();
      if (this.lastError) {
        this.logger.log(`${this.name} is running again.`);
        this.lastError = null;
      }
    } catch (error) {
      const message = (error as Error).message;
      if (message !== this.lastError) {
        this.logger.warn(`${this.name} paused: ${message}`);
        this.lastError = message;
      }
    }
  }
}

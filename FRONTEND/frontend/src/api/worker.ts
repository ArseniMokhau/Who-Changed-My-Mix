import { getJson } from './client';
import type { WorkerStatus } from './types';

export function getWorkerStatus(): Promise<WorkerStatus> {
  return getJson<WorkerStatus>('/api/worker');
}

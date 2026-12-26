export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:3000';

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

/** NestJS error bodies carry `message` as a string or a list of strings. */
export function errorMessage(body: unknown): string | null {
  if (typeof body !== 'object' || body === null || !('message' in body)) {
    return null;
  }
  const { message } = body;
  if (typeof message === 'string') return message;
  if (Array.isArray(message) && message.every((m) => typeof m === 'string')) {
    return message.join(' ');
  }
  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<{ data: T; status: number }> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError(`Cannot reach the API at ${API_URL}. Is it running?`, 0);
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      errorMessage(body) ?? `Request failed with status ${response.status}.`,
      response.status,
    );
  }
  return { data: body as T, status: response.status };
}

export async function getJson<T>(path: string): Promise<T> {
  return (await request<T>(path)).data;
}

/** The text exactly as the server sent it, for hashing. */
export async function getText(path: string): Promise<string> {
  const response = await fetch(`${API_URL}${path}`).catch(() => null);
  if (!response?.ok) {
    throw new ApiError(`Could not load ${path}.`, response?.status ?? 0);
  }
  return response.text();
}

export async function sendJson<T>(method: 'POST' | 'PUT', path: string, body: unknown): Promise<T> {
  const headers = { 'Content-Type': 'application/json' };
  return (await request<T>(path, { method, headers, body: JSON.stringify(body) })).data;
}

export function postForm<T>(path: string, form: FormData): Promise<{ data: T; status: number }> {
  return request<T>(path, { method: 'POST', body: form });
}

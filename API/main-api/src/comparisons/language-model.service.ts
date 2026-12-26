import { Inject, Injectable } from '@nestjs/common';
import type { TextQuestion } from './comparison-result';
import { LANGUAGE_MODEL_CONFIG } from './language-model.config';
import type { LanguageModelConfig } from './language-model.config';

const MAX_TOKENS = 800;

interface OllamaAnswer {
  message?: { content?: string };
  done_reason?: string;
  error?: string;
}

/** Asks a local language model through Ollama. The same request as AI/ai-worker/language_model.py. */
@Injectable()
export class LanguageModelService {
  constructor(
    @Inject(LANGUAGE_MODEL_CONFIG)
    private readonly config: LanguageModelConfig,
  ) {}

  get enabled(): boolean {
    return this.config.enabled;
  }

  /** The raw answer, still unchecked. Throws when there is none. */
  async ask(question: TextQuestion): Promise<string> {
    const { url, model, timeoutMs } = this.config;
    const response = await fetch(`${url}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(timeoutMs),
      body: JSON.stringify({
        model,
        messages: question.messages,
        format: question.schema, // Ollama allows only answers of this form
        stream: false,
        keep_alive: '10m',
        // Models without a thinking mode may refuse this field.
        ...(model.startsWith('qwen') ? { think: false } : {}),
        options: { temperature: 0, seed: 0, num_predict: MAX_TOKENS },
      }),
    });
    const answer = (await response.json()) as OllamaAnswer;
    if (!response.ok || answer.error) {
      throw new Error(answer.error ?? `Ollama answered ${response.status}.`);
    }
    if (answer.done_reason === 'length' || !answer.message?.content) {
      throw new Error('The answer is empty or was cut off.');
    }
    return answer.message.content;
  }
}

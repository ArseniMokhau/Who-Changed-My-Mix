export const LANGUAGE_MODEL_CONFIG = Symbol('LANGUAGE_MODEL_CONFIG');

export interface LanguageModelConfig {
  enabled: boolean;
  url: string;
  model: string;
  timeoutMs: number;
}

type Env = Record<string, string | undefined>;

/** Ollama on this computer. Without it every comparison still has a text of fixed sentences. */
export function loadLanguageModelConfig(
  env: Env = process.env,
): LanguageModelConfig {
  const enabled = env.LLM_ENABLED || 'true';
  if (enabled !== 'true' && enabled !== 'false') {
    throw new Error(`LLM_ENABLED must be true or false, got "${enabled}".`);
  }
  const seconds = Number(env.LLM_TIMEOUT_SEC || 180); // the first answer also loads the model
  if (!Number.isInteger(seconds) || seconds < 1) {
    throw new Error(
      `LLM_TIMEOUT_SEC must be a whole number of at least 1, got "${env.LLM_TIMEOUT_SEC}".`,
    );
  }
  return {
    enabled: enabled === 'true',
    url: (env.LLM_URL || 'http://127.0.0.1:11434').replace(/\/+$/, ''),
    model: env.LLM_MODEL || 'qwen3.5:4b',
    timeoutMs: seconds * 1000,
  };
}

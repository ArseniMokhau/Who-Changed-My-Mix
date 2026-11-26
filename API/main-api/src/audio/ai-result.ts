/** Body the AI worker posts to /audio/webhook/ai-result. */
export interface AiResultBody {
  metadataId: string;
  /** Missing in payloads from workers older than the failure reporting. */
  status?: 'completed' | 'failed';
  score?: number;
  isManipulated?: boolean;
  error?: string;
}

export interface AiResultUpdate {
  status: 'completed' | 'failed';
  manipulationScore: number | null;
  isManipulated: boolean | null;
  aiError: string | null;
}

export function toAiResultUpdate(body: AiResultBody): AiResultUpdate {
  if (body.status === 'failed') {
    return {
      status: 'failed',
      manipulationScore: null,
      isManipulated: null,
      aiError:
        body.error || 'The AI worker reported a failure without a reason.',
    };
  }
  return {
    status: 'completed',
    manipulationScore: body.score ?? null,
    isManipulated: body.isManipulated ?? null,
    aiError: null,
  };
}

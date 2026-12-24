import { LanguageModelService } from './language-model.service';

const question = {
  messages: [{ role: 'user', content: 'facts' }],
  schema: { type: 'object' },
};
const service = (model: string) =>
  new LanguageModelService({
    enabled: true,
    url: 'http://ollama',
    model,
    timeoutMs: 1000,
  });
const answers = (body: unknown, status = 200) =>
  jest
    .spyOn(global, 'fetch')
    .mockResolvedValue(new Response(JSON.stringify(body), { status }));

afterEach(() => jest.restoreAllMocks());

describe('LanguageModelService', () => {
  it('asks for JSON in the given form, without chance and without thinking', async () => {
    const fetch = answers({ message: { content: '{}' } });

    await expect(service('qwen3.5:4b').ask(question)).resolves.toBe('{}');

    const [url, init] = fetch.mock.calls[0];
    expect(url).toBe('http://ollama/api/chat');
    expect(JSON.parse(init!.body as string)).toMatchObject({
      messages: question.messages,
      format: question.schema,
      think: false,
      options: { temperature: 0 },
    });
  });

  it('does not send "think" to models that may refuse it', async () => {
    const fetch = answers({ message: { content: '{}' } });

    await service('gemma3:4b').ask(question);

    expect(fetch.mock.calls[0][1]!.body).not.toContain('think');
  });

  it('throws when there is no usable answer', async () => {
    answers({ error: 'model not found' }, 404);
    await expect(service('x').ask(question)).rejects.toThrow('model not found');
    answers({ message: { content: '{"a' }, done_reason: 'length' });
    await expect(service('x').ask(question)).rejects.toThrow('cut off');
  });
});

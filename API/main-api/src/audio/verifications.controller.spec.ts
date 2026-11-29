import { NotFoundException } from '@nestjs/common';
import type { Response } from 'express';
import type { AudioService } from './audio.service';
import type { AiState, VerificationResponse } from './verification.dto';
import { VerificationsController } from './verifications.controller';

const ID = '5b0c1a64-6f6e-4a53-9c43-2f0d1a2b3c4d';

function verification(status: AiState): VerificationResponse {
  return {
    id: ID,
    fileName: 'mix.wav',
    createdAt: '2026-11-22T10:00:00.000Z',
    updatedAt: '2026-11-22T10:00:01.000Z',
    blockchain: {
      fileHash: null,
      match: 'NOT_REGISTERED',
      matchedSong: null,
      proof: null,
    },
    ai: {
      status,
      score: null,
      isManipulated: null,
      error: null,
      label: null,
      segments: null,
      modelVersion: null,
    },
  };
}

function setup(found: VerificationResponse | null) {
  const audioService = {
    getVerification: jest.fn(() => Promise.resolve(found)),
  };
  const res = { setHeader: jest.fn() };
  const controller = new VerificationsController(
    audioService as unknown as AudioService,
  );
  return { controller, res };
}

describe('VerificationsController.findOne', () => {
  it('asks clients to poll again in 2 s while the AI is still working', async () => {
    const { controller, res } = setup(verification('PENDING'));

    await controller.findOne(ID, res as unknown as Response);

    expect(res.setHeader).toHaveBeenCalledWith('Retry-After', '2');
  });

  it('sends no Retry-After once the AI has answered', async () => {
    for (const status of ['COMPLETED', 'FAILED'] as const) {
      const { controller, res } = setup(verification(status));

      await controller.findOne(ID, res as unknown as Response);

      expect(res.setHeader).not.toHaveBeenCalled();
    }
  });

  it('answers 404 for an unknown id', async () => {
    const { controller, res } = setup(null);

    await expect(
      controller.findOne(ID, res as unknown as Response),
    ).rejects.toBeInstanceOf(NotFoundException);
  });
});

import {
  BadRequestException,
  Controller,
  Get,
  NotFoundException,
  Param,
  ParseUUIDPipe,
  Post,
  Query,
  Res,
  UploadedFile,
  UseInterceptors,
} from '@nestjs/common';
import { FileInterceptor } from '@nestjs/platform-express';
import type { Response } from 'express';
import { parseLimit } from '../common/limit';
import { AudioService } from './audio.service';
import type {
  VerificationListResponse,
  VerificationResponse,
} from './verification.dto';

/**
 * A verification is one uploaded file checked against the chain and by the AI.
 * The older /audio/verify and /audio/status/:id routes do the same and stay for now.
 */
@Controller('api/verifications')
export class VerificationsController {
  constructor(private readonly audioService: AudioService) {}

  /** Answers right away; poll GET /api/verifications/:id until ai.status is not PENDING. */
  @Post()
  @UseInterceptors(FileInterceptor('file'))
  async create(
    @UploadedFile() file: Express.Multer.File | undefined,
    @Res({ passthrough: true }) res: Response,
  ): Promise<VerificationResponse> {
    if (!file) {
      throw new BadRequestException(
        'An audio file is required in the "file" field.',
      );
    }
    const record = await this.audioService.processNewFile(file);
    res.location(`/api/verifications/${record.id}`);
    const [verification] = await this.audioService.toVerifications([record]);
    return verification;
  }

  /** Newest first (default 20, at most 100), with totals over all verifications. */
  @Get()
  list(@Query('limit') limit?: string): Promise<VerificationListResponse> {
    return this.audioService.listVerifications(parseLimit(limit, 20, 100));
  }

  /** While the AI is still working, Retry-After tells clients when to ask again. */
  @Get(':id')
  async findOne(
    @Param('id', ParseUUIDPipe) id: string,
    @Res({ passthrough: true }) res: Response,
  ): Promise<VerificationResponse> {
    const verification = await this.audioService.getVerification(id);
    if (!verification) {
      throw new NotFoundException(`Verification ${id} not found.`);
    }
    if (verification.ai.status === 'PENDING') {
      res.setHeader('Retry-After', '2');
    }
    return verification;
  }
}

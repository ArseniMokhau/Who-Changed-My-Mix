import {
  Body,
  Controller,
  Get,
  HttpCode,
  Param,
  ParseUUIDPipe,
  Post,
  Put,
  Query,
  Res,
  UploadedFile,
  UseInterceptors,
} from '@nestjs/common';
import type { Response } from 'express';
import { parseLimit } from '../common/limit';
import { AudioUpload } from '../versions/upload';
import type { ComparisonResponse } from './comparison.dto';
import { parseCheckedText, parseWorkerResult } from './comparison-result';
import { parseNewComparison } from './comparison-rules';
import { ComparisonsService } from './comparisons.service';

@Controller('api/comparisons')
export class ComparisonsController {
  constructor(private readonly comparisons: ComparisonsService) {}

  /**
   * Compares the version `originalId` with the version `suspectId` or with an uploaded file.
   * 201 for a new comparison, 200 when the same one was already made.
   */
  @Post()
  @UseInterceptors(AudioUpload())
  async create(
    @UploadedFile() file: Express.Multer.File | undefined,
    @Body() body: unknown,
    @Res({ passthrough: true }) res: Response,
  ): Promise<ComparisonResponse> {
    const input = parseNewComparison(body, file !== undefined);
    const { comparison, isNew } = await this.comparisons.create(input, file);
    res.status(isNew ? 201 : 200);
    res.location(`/api/comparisons/${comparison.id}`);
    return this.comparisons.describe(comparison);
  }

  /** Newest first (default 20, at most 100). */
  @Get()
  async list(
    @Query('limit') limit?: string,
  ): Promise<{ items: ComparisonResponse[] }> {
    const found = await this.comparisons.list(parseLimit(limit, 20, 100));
    return {
      items: await Promise.all(found.map((c) => this.comparisons.describe(c))),
    };
  }

  @Get(':id')
  async findOne(
    @Param('id', ParseUUIDPipe) id: string,
  ): Promise<ComparisonResponse> {
    return this.comparisons.describe(await this.comparisons.get(id));
  }

  /** Sent by the worker when it has measured both files. */
  @Put(':id/result')
  @HttpCode(204)
  async saveResult(
    @Param('id', ParseUUIDPipe) id: string,
    @Body() body: unknown,
  ): Promise<void> {
    await this.comparisons.saveResult(id, parseWorkerResult(body));
  }

  /** Sent by the worker when it has checked the answer of the language model. */
  @Put(':id/text')
  @HttpCode(204)
  async saveText(
    @Param('id', ParseUUIDPipe) id: string,
    @Body() body: unknown,
  ): Promise<void> {
    await this.comparisons.saveText(id, parseCheckedText(body));
  }
}

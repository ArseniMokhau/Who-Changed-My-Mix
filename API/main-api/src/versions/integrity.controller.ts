import {
  BadRequestException,
  Controller,
  HttpCode,
  Post,
  UploadedFile,
  UseInterceptors,
} from '@nestjs/common';
import { IntegrityService } from './integrity.service';
import type { IntegrityResponse } from './integrity.service';
import { AudioUpload } from './upload';

@Controller('api/integrity-checks')
export class IntegrityController {
  constructor(private readonly integrity: IntegrityService) {}

  /** Which registered version is this file? Nothing is saved, so the answer is 200 and not 201. */
  @Post()
  @HttpCode(200)
  @UseInterceptors(AudioUpload())
  check(
    @UploadedFile() file: Express.Multer.File | undefined,
  ): Promise<IntegrityResponse> {
    if (!file) {
      throw new BadRequestException([
        'An audio file is required in the "file" field.',
      ]);
    }
    return this.integrity.check(file);
  }
}

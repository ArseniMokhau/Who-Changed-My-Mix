import {
  Body,
  Controller,
  Get,
  Param,
  ParseUUIDPipe,
  Put,
  StreamableFile,
} from '@nestjs/common';
import type { VersionResponse } from './version.dto';
import { parseSignature } from './version-rules';
import { VersionsService } from './versions.service';

@Controller('api/versions')
export class VersionsController {
  constructor(private readonly versions: VersionsService) {}

  @Get(':id')
  async findOne(
    @Param('id', ParseUUIDPipe) id: string,
  ): Promise<VersionResponse> {
    const [response] = await this.versions.describe([
      await this.versions.get(id),
    ]);
    return response;
  }

  /** The metadata exactly as it was signed: its SHA-256 is the `metadataHash`. */
  @Get(':id/metadata')
  async metadata(
    @Param('id', ParseUUIDPipe) id: string,
  ): Promise<StreamableFile> {
    return new StreamableFile(await this.versions.metadata(id), {
      type: 'application/json; charset=utf-8',
    });
  }

  /** Body `{ "signature": "0x…" }`, made by the author's wallet from the `signatureRequest`. */
  @Put(':id/signature')
  async sign(
    @Param('id', ParseUUIDPipe) id: string,
    @Body() body: unknown,
  ): Promise<VersionResponse> {
    const version = await this.versions.sign(id, parseSignature(body));
    const [response] = await this.versions.describe([version]);
    return response;
  }
}

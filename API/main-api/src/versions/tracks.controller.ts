import {
  Body,
  Controller,
  Get,
  Param,
  ParseUUIDPipe,
  Post,
  Query,
  Res,
  UploadedFile,
  UseInterceptors,
} from '@nestjs/common';
import type { Response } from 'express';
import { parseLimit } from '../common/limit';
import { describeHistory } from './history';
import { TracksService } from './tracks.service';
import { AudioUpload } from './upload';
import { toTrackResponse } from './version.dto';
import type {
  TrackHistoryResponse,
  TrackListResponse,
  TrackResponse,
  VersionResponse,
} from './version.dto';
import { parseNewTrack, parseNewVersion } from './version-rules';
import { VersionsService } from './versions.service';

@Controller('api/tracks')
export class TracksController {
  constructor(
    private readonly tracks: TracksService,
    private readonly versions: VersionsService,
  ) {}

  @Post()
  async create(
    @Body() body: unknown,
    @Res({ passthrough: true }) res: Response,
  ): Promise<TrackResponse> {
    const track = await this.tracks.create(parseNewTrack(body));
    res.location(`/api/tracks/${track.id}`);
    return toTrackResponse(track);
  }

  /** Newest first (default 50, at most 200). */
  @Get()
  async list(@Query('limit') limit?: string): Promise<TrackListResponse> {
    const tracks = await this.tracks.list(parseLimit(limit, 50, 200));
    return { items: tracks.map(toTrackResponse) };
  }

  /** The track with its whole history. */
  @Get(':id')
  async findOne(
    @Param('id', ParseUUIDPipe) id: string,
  ): Promise<TrackHistoryResponse> {
    const track = await this.tracks.get(id);
    const versions = await this.versions.ofTrack(id);
    const history = describeHistory(versions);
    const described = await this.versions.describe(versions);
    return {
      ...toTrackResponse(track),
      versions: described.map((v) => ({ ...v, history: history.get(v.id)! })),
    };
  }

  /**
   * Proposes a version. The answer has a `signatureRequest` for the author's wallet;
   * the version counts once PUT /api/versions/:id/signature has accepted the signature.
   */
  @Post(':id/versions')
  @UseInterceptors(AudioUpload())
  async createVersion(
    @Param('id', ParseUUIDPipe) id: string,
    @UploadedFile() file: Express.Multer.File | undefined,
    @Body() body: unknown,
    @Res({ passthrough: true }) res: Response,
  ): Promise<VersionResponse> {
    const input = parseNewVersion(body, file !== undefined);
    const version = await this.versions.propose(id, file!, input);
    res.location(`/api/versions/${version.id}`);
    const [response] = await this.versions.describe([version]);
    return response;
  }
}

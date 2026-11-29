import {
  BadRequestException,
  Body,
  Controller,
  Get,
  HttpStatus,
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
import type {
  RegisterSongBody,
  SongListResponse,
  SongResponse,
} from './song.dto';
import { SongsService } from './songs.service';

@Controller('api/songs')
export class SongsController {
  constructor(private readonly songsService: SongsService) {}

  /**
   * Registers an original. Answers right away with status PENDING; poll
   * GET /api/songs/:id until it is CONFIRMED. 201 for a new song, 200 if the
   * same file was registered before.
   */
  @Post()
  @UseInterceptors(FileInterceptor('file'))
  async register(
    @UploadedFile() file: Express.Multer.File | undefined,
    @Body() body: RegisterSongBody,
    @Res({ passthrough: true }) res: Response,
  ): Promise<SongResponse> {
    if (!file) {
      throw new BadRequestException(
        'An audio file is required in the "file" field.',
      );
    }
    const title = body.title?.trim();
    if (!title) {
      throw new BadRequestException('A "title" is required.');
    }

    const { song, created } = await this.songsService.register(file.buffer, {
      title,
      artist: body.artist?.trim() || null,
      originalFileName: file.originalname,
    });

    if (created) {
      res.status(HttpStatus.CREATED).location(`/api/songs/${song.id}`);
    } else {
      res.status(HttpStatus.OK);
    }
    const [response] = await this.songsService.describe([song]);
    return response;
  }

  /** Newest songs first (default 50, at most 200), with counts per status. */
  @Get()
  async list(@Query('limit') limit?: string): Promise<SongListResponse> {
    const { items, counts } = await this.songsService.list(
      parseLimit(limit, 50, 200),
    );
    return { items: await this.songsService.describe(items), counts };
  }

  @Get(':id')
  async findOne(@Param('id', ParseUUIDPipe) id: string): Promise<SongResponse> {
    const song = await this.songsService.findById(id);
    if (!song) {
      throw new NotFoundException(`Song ${id} not found.`);
    }
    const [response] = await this.songsService.describe([song]);
    return response;
  }
}

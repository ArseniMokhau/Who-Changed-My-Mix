import { FileInterceptor } from '@nestjs/platform-express';

/** Ten minutes of stereo WAV at 96 kHz and 24 bit are about 350 MB. A larger file is answered with 413. */
const MAX_FILE_BYTES = 400 * 1024 * 1024;

export const AudioUpload = () =>
  FileInterceptor('file', {
    limits: { fileSize: MAX_FILE_BYTES },
    defParamCharset: 'utf8', // file names are part of the signed metadata, also "bębny.wav"
  });

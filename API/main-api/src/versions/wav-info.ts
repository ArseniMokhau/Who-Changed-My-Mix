/** Channels and length of a WAV file, read from its header. Throws when it is not a WAV file. */
export function wavInfo(wav: Buffer): {
  channels: number;
  durationSec: number;
} {
  if (
    wav.length < 12 ||
    wav.toString('latin1', 0, 4) !== 'RIFF' ||
    wav.toString('latin1', 8, 12) !== 'WAVE'
  ) {
    throw new Error('Not a WAV file.');
  }
  let channels = 0;
  let bytesPerSecond = 0;
  for (let at = 12; at + 8 <= wav.length; ) {
    const name = wav.toString('latin1', at, at + 4);
    const size = wav.readUInt32LE(at + 4);
    if (name === 'fmt ') {
      channels = wav.readUInt16LE(at + 10);
      bytesPerSecond = wav.readUInt32LE(at + 16);
    }
    if (name === 'data' && bytesPerSecond > 0) {
      return {
        channels,
        durationSec: Math.round((size / bytesPerSecond) * 1000) / 1000,
      };
    }
    at += 8 + size + (size % 2); // chunks are padded to an even length
  }
  throw new Error('The WAV file has no audio.');
}

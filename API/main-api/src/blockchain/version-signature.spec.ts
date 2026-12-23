import { Wallet } from 'ethers';
import {
  isSignedByAuthor,
  normalizeAddress,
  signatureRequest,
  VERSION_TYPES,
} from './version-signature';

const CONTRACT = '0x5FbDB2315678afecb367f032d93F642f64180aa3';
const author = new Wallet('0x' + '11'.repeat(32));
const request = signatureRequest(31337, CONTRACT, {
  fileHash: '0x' + 'aa'.repeat(32),
  parents: ['0x' + 'bb'.repeat(32)],
  metadataHash: '0x' + 'cc'.repeat(32),
  author: author.address,
});

describe('isSignedByAuthor', () => {
  it('accepts the signature of the author', async () => {
    const signature = await author.signTypedData(
      request.domain,
      VERSION_TYPES,
      request.message,
    );

    expect(isSignedByAuthor(request, signature)).toBe(true);
  });

  it('rejects another signer, changed metadata, another chain and garbage', async () => {
    const stranger = new Wallet('0x' + '22'.repeat(32));
    const foreign = await stranger.signTypedData(
      request.domain,
      VERSION_TYPES,
      request.message,
    );
    const own = await author.signTypedData(
      request.domain,
      VERSION_TYPES,
      request.message,
    );
    const otherMetadata = {
      ...request.message,
      metadataHash: '0x' + 'dd'.repeat(32),
    };

    expect(isSignedByAuthor(request, foreign)).toBe(false);
    expect(
      isSignedByAuthor(signatureRequest(31337, CONTRACT, otherMetadata), own),
    ).toBe(false);
    expect(
      isSignedByAuthor(signatureRequest(1, CONTRACT, request.message), own),
    ).toBe(false);
    expect(isSignedByAuthor(request, '0x1234')).toBe(false);
  });
});

describe('normalizeAddress', () => {
  it('adds the checksum and refuses what is not an address', () => {
    expect(normalizeAddress(CONTRACT.toLowerCase())).toBe(CONTRACT);
    expect(normalizeAddress('0x1234')).toBeNull();
  });
});

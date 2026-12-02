import { describe, expect, it } from 'vitest';

import { deviceLabel, fileName, fileSize, gigabytes, gigabytesNeeded, percent } from './format';

describe('gigabytes', () => {
  it('rounds to the binary gigabytes graphics cards are sold by', () => {
    expect(gigabytes(8_585_216_000)).toBe('8 GB');
  });
});

describe('gigabytesNeeded', () => {
  it('rounds up, so a need never reads as less than it is', () => {
    expect(gigabytesNeeded(8.19 * 1024 ** 3)).toBe('9 GB');
  });
});

describe('fileSize', () => {
  it('says gigabytes to a tenth, megabytes whole, and never 0 MB for a small file', () => {
    expect(fileSize(2_494_815_972)).toBe('2.3 GB');
    expect(fileSize(605_143_284)).toBe('577 MB');
    expect(fileSize(195)).toBe('< 1 MB');
  });
});

describe('fileName', () => {
  it('keeps the last part of a path, whichever slashes it uses', () => {
    expect(fileName(String.raw`C:\Pictures\owl.png`)).toBe('owl.png');
    expect(fileName('/home/me/owl.png')).toBe('owl.png');
  });
});

describe('percent', () => {
  it('never shows 100% before the end', () => {
    expect(percent(999, 1000)).toBe('99%');
  });
});

describe('deviceLabel', () => {
  it('names an NVIDIA card with its memory, and warns about the processor', () => {
    expect(deviceLabel({ kind: 'cuda', name: 'RTX 5060 Laptop', memoryBytes: 8 * 1024 ** 3 })).toBe(
      'RTX 5060 Laptop · 8 GB',
    );
    expect(deviceLabel({ kind: 'cpu', name: 'x86', memoryBytes: null })).toBe(
      'Processor only, slow',
    );
  });
});

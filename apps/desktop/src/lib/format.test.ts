import { describe, expect, it } from 'vitest';

import { deviceLabel, gigabytes, gigabytesNeeded, percent } from './format';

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

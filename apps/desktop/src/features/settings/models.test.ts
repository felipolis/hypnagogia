import { describe, expect, it } from 'vitest';

import type { DownloadedModel } from '$lib/ipc';

import { modelsOnDisk, totalBytes } from './models';

const ON_DISK: DownloadedModel[] = [
  { kind: 'vqgan', name: 'imagenet-16384', bytes: 900, partial: false },
  {
    kind: 'clip',
    name: 'models--timm--vit_base_patch16_clip_224.openai',
    bytes: 500,
    partial: false,
  },
  { kind: 'clip', name: 'vit-b-32', bytes: 400, partial: false },
  { kind: 'clip', name: 'rn50', bytes: 150, partial: true },
  { kind: 'clip', name: '.locks', bytes: 0, partial: false },
];

describe('modelsOnDisk', () => {
  it('names each model of the catalog as a painter or a critic, in order', () => {
    expect(modelsOnDisk(ON_DISK).named.map((named) => named.label)).toEqual([
      'ImageNet 16384, a painter',
      'ViT-B/32, a critic',
      'RN50, a critic, partly downloaded',
    ]);
  });

  it('keeps everything else together, as leftovers', () => {
    const { leftovers } = modelsOnDisk(ON_DISK);
    expect(leftovers.map((leftover) => leftover.name)).toEqual([
      'models--timm--vit_base_patch16_clip_224.openai',
      '.locks',
    ]);
    expect(totalBytes(leftovers)).toBe(500);
  });
});

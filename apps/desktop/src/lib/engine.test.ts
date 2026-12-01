import { describe, expect, it } from 'vitest';

import { currentSettings, type DreamSettings } from './engine';

const SETTINGS: DreamSettings = {
  prompts: ['a lighthouse'],
  vqgan: 'imagenet-16384',
  perceptors: ['vit-b-32'],
  width: 512,
  height: 288,
  iterations: 300,
  stepSize: 0.1,
  cutouts: 64,
  cutPower: 1,
  seed: 7,
  initImage: null,
  initWeight: 0,
};

describe('currentSettings', () => {
  it('keeps the settings saved today as they are', () => {
    expect(currentSettings(SETTINGS)).toEqual(SETTINGS);
  });

  it('reads the single critic of a version 0.1 recipe', () => {
    const saved = {
      prompts: ['a lighthouse'],
      vqgan: 'imagenet-16384',
      perceptor: 'vit-b-32',
      width: 512,
      height: 288,
      iterations: 300,
      stepSize: 0.1,
      cutouts: 64,
      cutPower: 1,
      seed: 7,
      initImage: null,
      initWeight: 0,
    };
    expect(currentSettings(saved)).toEqual(SETTINGS);
  });
});

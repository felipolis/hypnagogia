import { describe, expect, it } from 'vitest';

import type { DreamSettings } from '$lib/engine';

import {
  type Dream,
  type Phase,
  MEMORY_ADVICE,
  dismissed,
  failed,
  follow,
  onStage,
  trashed,
  underWay,
  waiting,
} from './session';

const SETTINGS: DreamSettings = {
  prompts: ['a lighthouse'],
  vqgan: 'imagenet-16384',
  perceptors: ['vit-b-32'],
  width: 512,
  height: 288,
  iterations: 100,
  stepSize: 0.1,
  cutouts: 40,
  cutPower: 1,
  seed: null,
  initImage: null,
  initWeight: 0,
};

/** A dream of the session, with a ticket once it has been asked for. */
function dream(key: number, phase: Phase): Dream {
  return {
    key,
    ticket:
      phase === 'requesting'
        ? null
        : { id: `dream-${String(key)}`, folder: `/dreams/${String(key)}` },
    prompt: `prompt ${String(key)}`,
    settings: SETTINGS,
    phase,
    download: null,
    iteration: 0,
    iterations: 100,
    width: 512,
    height: 288,
    seed: null,
    preview: null,
    image: null,
    failure: null,
  };
}

const id = (key: number): string => `dream-${String(key)}`;

describe('the queue', () => {
  it('serves the oldest dream that has not ended, and keeps the rest waiting in order', () => {
    const dreams = [
      dream(0, 'done'),
      dream(1, 'dreaming'),
      dream(2, 'waiting'),
      dream(3, 'requesting'),
    ];
    expect(underWay(dreams)?.key).toBe(1);
    expect(waiting(dreams).map((pending) => pending.key)).toEqual([2, 3]);
  });

  it('has nothing under way once every dream has ended', () => {
    const dreams = [dream(0, 'done'), dream(1, 'failed')];
    expect(underWay(dreams)).toBeNull();
    expect(waiting(dreams)).toEqual([]);
  });
});

describe('the stage', () => {
  it('shows the dream being dreamed', () => {
    expect(onStage([dream(0, 'done'), dream(1, 'dreaming'), dream(2, 'waiting')], null)?.key).toBe(
      1,
    );
  });

  it('keeps a finished dream in view while the next one waits for its models', () => {
    expect(onStage([dream(0, 'done'), dream(1, 'waiting')], null)?.key).toBe(0);
  });

  it('shows the first dream as soon as it is asked for', () => {
    expect(onStage([dream(0, 'requesting')], null)?.key).toBe(0);
  });

  it('shows the dream picked, and follows the one under way again once it has left', () => {
    const dreams = [dream(0, 'done'), dream(1, 'dreaming'), dream(2, 'waiting')];
    expect(onStage(dreams, 2)?.key).toBe(2);
    expect(onStage(dreams.slice(0, 2), 2)?.key).toBe(1);
  });
});

describe('following the engine', () => {
  it('applies an event to its own dream only', () => {
    const dreams = follow([dream(0, 'dreaming'), dream(1, 'waiting')], {
      type: 'step',
      id: id(0),
      iteration: 9,
      loss: 0.5,
      preview: 'data:image/jpeg;base64,',
    });
    expect(dreams[0]?.iteration).toBe(10);
    expect(dreams[1]?.iteration).toBe(0);
  });

  it('starts the dream under way and keeps a Stop pressed meanwhile', () => {
    const started = {
      type: 'started',
      id: id(0),
      seed: 7,
      width: 512,
      height: 288,
      iterations: 200,
    } as const;
    expect(follow([dream(0, 'waiting')], started)[0]?.phase).toBe('dreaming');
    expect(follow([dream(0, 'cancelling')], started)[0]?.phase).toBe('cancelling');
  });

  it('keeps a finished dream with its image, and lets its last preview go', () => {
    const forming = { ...dream(0, 'dreaming'), preview: 'data:image/jpeg;base64,' };
    const [done] = follow([forming], {
      type: 'done',
      id: id(0),
      image: '/dreams/0/dream.png',
      video: '/dreams/0/dream.mp4',
      recipe: '/dreams/0/recipe.json',
    });
    expect(done).toMatchObject({ phase: 'done', image: '/dreams/0/dream.png', preview: null });
  });

  it('takes a cancelled dream out of the session', () => {
    const dreams = follow([dream(0, 'dreaming'), dream(1, 'cancelling')], {
      type: 'cancelled',
      id: id(1),
    });
    expect(dreams.map((left) => left.key)).toEqual([0]);
  });

  it('fails a waiting dream the engine refused, and leaves the one under way alone', () => {
    const dreams = follow([dream(0, 'dreaming'), dream(1, 'waiting')], {
      type: 'failed',
      id: id(1),
      reason: 'request',
      message: 'refused',
    });
    expect(dreams.map((each) => each.phase)).toEqual(['dreaming', 'failed']);
    expect(underWay(dreams)?.key).toBe(0);
  });

  it('says what to change when a dream runs out of memory', () => {
    const [ran] = follow([dream(0, 'dreaming')], {
      type: 'failed',
      id: id(0),
      reason: 'memory',
      message: 'out of memory',
    });
    expect(ran?.failure).toBe(MEMORY_ADVICE);
  });

  it('never changes a dream that has ended', () => {
    const ended = failed(dream(0, 'dreaming'), 'The engine stopped.');
    expect(
      follow([ended], { type: 'step', id: id(0), iteration: 3, loss: 1, preview: '' }),
    ).toEqual([ended]);
  });
});

describe('taking a dream off the row', () => {
  it('takes a dream that has ended off, and leaves the others', () => {
    const dreams = [dream(0, 'done'), dream(1, 'failed'), dream(2, 'dreaming')];
    expect(dismissed(dreams, 0).map((left) => left.key)).toEqual([1, 2]);
    expect(dismissed(dreams, 1).map((left) => left.key)).toEqual([0, 2]);
  });

  it('keeps a dream that has not ended: only Stop lets it go', () => {
    const dreams = [dream(0, 'dreaming'), dream(1, 'waiting')];
    expect(dismissed(dreams, 0)).toEqual(dreams);
    expect(dismissed(dreams, 1)).toEqual(dreams);
  });
});

describe('a dream whose folder went to the trash', () => {
  it('leaves the row, and the dreams saved elsewhere stay', () => {
    const dreams = [dream(0, 'done'), dream(1, 'done'), dream(2, 'failed')];
    expect(trashed(dreams, '/dreams/1').map((left) => left.key)).toEqual([0, 2]);
  });

  it('keeps a dream that has not ended', () => {
    const dreams = [dream(0, 'dreaming'), dream(1, 'requesting')];
    expect(trashed(dreams, '/dreams/0')).toEqual(dreams);
  });
});

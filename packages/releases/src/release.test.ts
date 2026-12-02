import { describe, expect, it, vi } from 'vitest';

import { RELEASE } from './fixtures.ts';
import { fetchLatestRelease, parseRelease, versionOf } from './release.ts';

describe('versionOf', () => {
  it('drops the tag prefix', () => {
    expect(versionOf(RELEASE)).toBe('0.3.0');
  });
});

describe('parseRelease', () => {
  it('accepts a release', () => {
    expect(parseRelease(RELEASE)).toEqual(RELEASE);
  });

  it('keeps only the parts Hypnagogia reads', () => {
    const payload = {
      ...RELEASE,
      draft: false,
      assets: RELEASE.assets.map((asset) => ({ ...asset, download_count: 0 })),
    };
    expect(parseRelease(payload)).toEqual(RELEASE);
  });

  it('accepts a release without notes', () => {
    expect(parseRelease({ ...RELEASE, body: null }).body).toBeNull();
    const withoutNotes = {
      tag_name: RELEASE.tag_name,
      html_url: RELEASE.html_url,
      assets: RELEASE.assets,
    };
    expect(parseRelease(withoutNotes)).not.toHaveProperty('body');
  });

  it.each([
    null,
    'Not Found',
    { message: 'Not Found' },
    [RELEASE],
    { ...RELEASE, body: 42 },
    { ...RELEASE, assets: [null] },
    { ...RELEASE, assets: [{ name: 'Hypnagogia.dmg', browser_download_url: 'https://x.test' }] },
    { ...RELEASE, assets: [{ name: 'Hypnagogia.dmg', size: '4 MB', browser_download_url: '' }] },
  ])('rejects %j', (payload) => {
    expect(() => parseRelease(payload)).toThrow('unexpected shape');
  });
});

describe('fetchLatestRelease', () => {
  it('returns the release GitHub sends', async () => {
    const fetchImpl = vi.fn(() => Promise.resolve(Response.json(RELEASE)));
    await expect(fetchLatestRelease('https://api.test/latest', fetchImpl)).resolves.toEqual(
      RELEASE,
    );
  });

  it('fails when GitHub refuses, so the page keeps its plain links', async () => {
    const fetchImpl = vi.fn(() => Promise.resolve(new Response('rate limited', { status: 403 })));
    await expect(fetchLatestRelease('https://api.test/latest', fetchImpl)).rejects.toThrow('403');
  });
});

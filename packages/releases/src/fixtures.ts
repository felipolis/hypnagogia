/** A release like the ones the release workflow publishes, for the tests. */
import type { Release } from './release.ts';

export const DOWNLOADS = 'https://github.com/felipolis/hypnagogia/releases/download/v0.3.0';

export const RELEASE: Release = {
  tag_name: 'v0.3.0',
  html_url: 'https://github.com/felipolis/hypnagogia/releases/tag/v0.3.0',
  body: '## 0.3.0\n\n### Features\n\n* watch a dream form, frame by frame',
  assets: [
    'Hypnagogia-0.3.0-1.x86_64.rpm',
    'Hypnagogia_0.3.0_amd64.AppImage',
    'Hypnagogia_0.3.0_amd64.deb',
    'Hypnagogia_0.3.0_universal.app.tar.gz',
    'Hypnagogia_0.3.0_universal.dmg',
    'Hypnagogia_0.3.0_x64-setup.exe',
    'Hypnagogia_0.3.0_x64_en-US.msi',
  ].map((name, index) => ({
    name,
    size: (index + 1) * 1_000_000,
    browser_download_url: `${DOWNLOADS}/${name}`,
  })),
};

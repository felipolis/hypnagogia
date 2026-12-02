/**
 * Points the download buttons at the installer for the visitor's system, from the latest
 * release. The page works without it: the buttons then open the latest release on GitHub.
 */
import {
  formatSize,
  installersOf,
  type Platform,
  recommendedInstaller,
  versionOf,
} from '@hypnagogia/releases';

import { DOWNLOADS_URL } from '../site';

import { currentSystem, detectPlatform, PLATFORM_NAMES } from './platform';
import { latestRelease } from './release';

function setText(root: ParentNode, selector: string, text: string): void {
  const element = root.querySelector(selector);
  if (element) {
    element.textContent = text;
  }
}

function prepareButton(button: HTMLAnchorElement, platform: Platform | null): void {
  for (const icon of button.querySelectorAll<HTMLElement>('[data-platform-icon]')) {
    icon.hidden = icon.dataset.platformIcon !== (platform ?? 'none');
  }
  if (platform) {
    setText(button, '[data-download-label]', `Download for ${PLATFORM_NAMES[platform]}`);
  } else {
    // A phone or a tablet: the Atelier page lists every system, to send a link or come back.
    button.href = DOWNLOADS_URL;
    setText(button, '[data-download-label]', 'Get the Atelier for your computer');
  }
}

export async function wireDownloadButtons(): Promise<void> {
  const platform = detectPlatform(currentSystem());
  const buttons = [...document.querySelectorAll<HTMLAnchorElement>('[data-download]')];
  for (const button of buttons) {
    prepareButton(button, platform);
  }
  if (!platform) {
    return;
  }

  const release = await latestRelease();
  const installer = recommendedInstaller(installersOf(release), platform);
  if (!installer) {
    return;
  }
  const detail = `v${versionOf(release)} · ${formatSize(installer.size)}`;
  for (const button of buttons) {
    button.href = installer.url;
    setText(button, '[data-download-detail]', detail);
  }
}

/**
 * Points the download button and the platform lists at the installers of the latest
 * release. The page works without it: every link then opens the latest release on GitHub.
 */
import {
  fetchLatestRelease,
  formatSize,
  type Installer,
  installersOf,
  type Platform,
  recommendedInstaller,
  versionOf,
} from '@hypnagogia/releases';

import { LATEST_RELEASE_API } from '../site';

import { currentSystem, detectPlatform, PLATFORM_NAMES } from './platform';

/** Where visitors on a phone are sent: the section listing every system. */
const ALL_PLATFORMS_ANCHOR = '#downloads';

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
    button.href = ALL_PLATFORMS_ANCHOR;
    setText(button, '[data-download-label]', 'Get the Atelier for your computer');
  }
}

function installerLink(installer: Installer): HTMLLIElement {
  const item = document.createElement('li');
  const link = document.createElement('a');
  link.href = installer.url;
  const label = document.createElement('span');
  label.textContent = installer.label;
  const details = document.createElement('span');
  details.className = 'details';
  details.textContent = `${installer.format} · ${formatSize(installer.size)}`;
  link.append(label, details);
  item.append(link);
  return item;
}

function fillPlatformLists(installers: readonly Installer[]): void {
  for (const list of document.querySelectorAll<HTMLElement>('[data-installers]')) {
    const links = installers.filter((installer) => installer.platform === list.dataset.installers);
    if (links.length > 0) {
      list.replaceChildren(...links.map(installerLink));
    }
  }
}

export async function wireDownloads(): Promise<void> {
  const platform = detectPlatform(currentSystem());
  const buttons = [...document.querySelectorAll<HTMLAnchorElement>('[data-download]')];
  for (const button of buttons) {
    prepareButton(button, platform);
  }
  for (const card of document.querySelectorAll<HTMLElement>('[data-platform]')) {
    card.toggleAttribute('data-current', card.dataset.platform === platform);
  }

  const release = await fetchLatestRelease(LATEST_RELEASE_API);
  const version = versionOf(release);
  const installers = installersOf(release);
  fillPlatformLists(installers);
  const installer = platform ? recommendedInstaller(installers, platform) : undefined;
  for (const button of buttons) {
    if (installer) {
      button.href = installer.url;
      setText(button, '[data-download-detail]', `v${version} · ${formatSize(installer.size)}`);
    }
  }
}

/**
 * Marks the visitor's own system among the platform cards, and lists each system's
 * installers from the latest release. The page works without it: every card then links to
 * the latest release on GitHub.
 */
import { formatSize, type Installer, installersOf } from '@hypnagogia/releases';

import { currentSystem, detectPlatform } from './platform';
import { latestRelease } from './release';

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

export async function wirePlatforms(): Promise<void> {
  const platform = detectPlatform(currentSystem());
  for (const card of document.querySelectorAll<HTMLElement>('[data-platform]')) {
    card.toggleAttribute('data-current', card.dataset.platform === platform);
  }

  const installers = installersOf(await latestRelease());
  for (const list of document.querySelectorAll<HTMLElement>('[data-installers]')) {
    const links = installers.filter((installer) => installer.platform === list.dataset.installers);
    if (links.length > 0) {
      list.replaceChildren(...links.map(installerLink));
    }
  }
}

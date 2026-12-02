/**
 * The Atelier's latest release, asked of GitHub once per page: the download buttons and the
 * platform cards share the answer instead of spending GitHub's hourly limit twice.
 */
import { fetchLatestRelease, type Release } from '@hypnagogia/releases';

import { LATEST_RELEASE_API } from '../site';

let request: Promise<Release> | undefined;

export function latestRelease(): Promise<Release> {
  request ??= fetchLatestRelease(LATEST_RELEASE_API);
  return request;
}

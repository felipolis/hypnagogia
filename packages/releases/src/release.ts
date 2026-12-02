/** A release as GitHub's REST API describes it, and how to read one. */

/** The parts of GitHub's release payload Hypnagogia reads. */
export interface Release {
  tag_name: string;
  html_url: string;
  /** The release notes, in Markdown. */
  body?: string | null;
  assets: readonly ReleaseAsset[];
}

export interface ReleaseAsset {
  name: string;
  size: number;
  browser_download_url: string;
}

/** "v0.2.0" becomes "0.2.0". */
export function versionOf(release: Release): string {
  return release.tag_name.replace(/^v/, '');
}

const UNEXPECTED_SHAPE = 'GitHub sent a release in an unexpected shape';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function parseAsset(value: unknown, index: number): ReleaseAsset {
  if (
    !isRecord(value) ||
    typeof value.name !== 'string' ||
    typeof value.size !== 'number' ||
    typeof value.browser_download_url !== 'string'
  ) {
    throw new Error(`${UNEXPECTED_SHAPE}: its file number ${String(index + 1)} is not a file.`);
  }
  return { name: value.name, size: value.size, browser_download_url: value.browser_download_url };
}

/**
 * Reads a payload as a release, keeping only the parts Hypnagogia reads.
 *
 * @throws when it is something else, such as an error message.
 */
export function parseRelease(value: unknown): Release {
  if (
    !isRecord(value) ||
    typeof value.tag_name !== 'string' ||
    typeof value.html_url !== 'string' ||
    !Array.isArray(value.assets)
  ) {
    throw new Error(`${UNEXPECTED_SHAPE}.`);
  }
  const { body } = value;
  if (body !== undefined && body !== null && typeof body !== 'string') {
    throw new Error(`${UNEXPECTED_SHAPE}: its notes are not text.`);
  }
  return {
    tag_name: value.tag_name,
    html_url: value.html_url,
    ...(body === undefined ? {} : { body }),
    assets: value.assets.map(parseAsset),
  };
}

/**
 * Fetches the latest published release.
 *
 * @throws when GitHub cannot be reached or answers with something else.
 */
export async function fetchLatestRelease(
  url: string,
  fetchImpl: typeof fetch = fetch,
): Promise<Release> {
  const response = await fetchImpl(url, { headers: { Accept: 'application/vnd.github+json' } });
  if (!response.ok) {
    throw new Error(`GitHub answered ${String(response.status)} for the latest release.`);
  }
  return parseRelease(await response.json());
}

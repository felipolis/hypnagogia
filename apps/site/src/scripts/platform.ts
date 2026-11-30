/** Which desktop system the visitor is on, to offer the Atelier for it. */
import type { Platform } from '@hypnagogia/releases';

/** What the browser says about the system it runs on. */
export interface SystemHints {
  userAgent: string;
  /** `navigator.userAgentData.platform`, where the browser has it. */
  platform?: string | undefined;
  /** `navigator.maxTouchPoints`: iPads report themselves as Macs otherwise. */
  maxTouchPoints: number;
}

/** Systems the Atelier does not run on, which could otherwise pass for Linux or a Mac. */
const UNSUPPORTED = /android|iphone|ipad|ipod|mobile|cros/i;

/** The desktop system the visitor uses, or `null` where the Atelier does not run. */
export function detectPlatform({
  userAgent,
  platform,
  maxTouchPoints,
}: SystemHints): Platform | null {
  const system = `${platform ?? ''} ${userAgent}`;
  if (UNSUPPORTED.test(system)) {
    return null;
  }
  if (/windows|win32|win64/i.test(system)) {
    return 'windows';
  }
  if (/mac/i.test(system)) {
    return maxTouchPoints > 1 ? null : 'mac';
  }
  if (/linux|x11/i.test(system)) {
    return 'linux';
  }
  return null;
}

/** The hints of the current browser. */
export function currentSystem(): SystemHints {
  const data = (navigator as Navigator & { userAgentData?: { platform?: string } }).userAgentData;
  return {
    userAgent: navigator.userAgent,
    platform: data?.platform,
    maxTouchPoints: navigator.maxTouchPoints,
  };
}

export const PLATFORM_NAMES: Readonly<Record<Platform, string>> = {
  windows: 'Windows',
  mac: 'macOS',
  linux: 'Linux',
};

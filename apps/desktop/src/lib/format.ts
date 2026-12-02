/** Numbers, devices and files in the words the interface uses. */
import type { Device } from './engine';

const BYTES_PER_GIB = 1024 ** 3;
const BYTES_PER_MIB = 1024 ** 2;
const PERCENT = 100;

/** "8 GB": graphics cards are sold by the binary gigabyte, rounded. */
export function gigabytes(bytes: number): string {
  return `${String(Math.round(bytes / BYTES_PER_GIB))} GB`;
}

/** "9 GB": what a card needs at least, so a need of 8.2 GiB does not read as 8 GB. */
export function gigabytesNeeded(bytes: number): string {
  return `${String(Math.ceil(bytes / BYTES_PER_GIB))} GB`;
}

/** "1.2 GB", "605 MB", "< 1 MB": how much room a download takes. */
export function fileSize(bytes: number): string {
  if (bytes >= BYTES_PER_GIB) {
    return `${(bytes / BYTES_PER_GIB).toFixed(1)} GB`;
  }
  return bytes < BYTES_PER_MIB ? '< 1 MB' : `${String(Math.round(bytes / BYTES_PER_MIB))} MB`;
}

/** A path's last part, "owl.png", on Windows as elsewhere. */
export function fileName(path: string): string {
  return path.split(/[\\/]/).at(-1) ?? path;
}

/** "45%" */
export function percent(done: number, total: number): string {
  return `${String(Math.floor((done / total) * PERCENT))}%`;
}

/** What the engine dreams on, in a few words. */
export function deviceLabel(device: Device): string {
  switch (device.kind) {
    case 'cuda':
      return device.memoryBytes === null
        ? device.name
        : `${device.name} · ${gigabytes(device.memoryBytes)}`;
    case 'mps':
      return device.name;
    case 'cpu':
      return 'Processor only, slow';
  }
}

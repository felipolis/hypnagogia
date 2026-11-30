/**
 * The gallery: every room with its works, each joined to its published media. Works whose
 * media is not published yet (the dreams still waiting for a larger GPU) are left out.
 */
import { getCollection, type CollectionEntry } from 'astro:content';

import roomOrder from '$collection/rooms.json';

// Bundled by Vite: each file gets a hashed URL in the built site.
const videos = import.meta.glob<string>('$collection/media/**/*.mp4', {
  query: '?url',
  import: 'default',
  eager: true,
});
const images = import.meta.glob<string>('$collection/media/**/*.webp', {
  query: '?url',
  import: 'default',
  eager: true,
});

const MEDIA_PREFIX = '/collection/media/';

export type Recipe = CollectionEntry<'works'>['data'];

export interface Work {
  /** "strange-creatures/a-cat-made-of-clouds" */
  id: string;
  room: string;
  /** The last part of the id, used in URLs. */
  slug: string;
  /** The prompts joined the way they were written: "a lighthouse | fog:-0.5". */
  title: string;
  recipe: Recipe;
  video: string;
  image: string;
}

export interface Room {
  id: string;
  name: string;
  description: string;
  works: Work[];
}

function mediaById(files: Record<string, string>): Map<string, string> {
  const byId = new Map<string, string>();
  for (const [path, url] of Object.entries(files)) {
    const start = path.indexOf(MEDIA_PREFIX) + MEDIA_PREFIX.length;
    byId.set(path.slice(start, path.lastIndexOf('.')), url);
  }
  return byId;
}

const videoById = mediaById(videos);
const imageById = mediaById(images);

function toWork(entry: CollectionEntry<'works'>): Work | undefined {
  const video = videoById.get(entry.id);
  const image = imageById.get(entry.id);
  if (video === undefined || image === undefined) {
    return undefined;
  }
  const [room = '', slug = ''] = entry.id.split('/');
  return {
    id: entry.id,
    room,
    slug,
    title: entry.data.prompts.join(' | '),
    recipe: entry.data,
    video,
    image,
  };
}

/**
 * Every room, with its published works, in the order `rooms.json` lists them (the content
 * loader keeps no order of its own).
 */
export async function getRooms(): Promise<Room[]> {
  const [roomEntries, workEntries] = await Promise.all([
    getCollection('rooms'),
    getCollection('works'),
  ]);
  const works = workEntries.map(toWork).filter((work): work is Work => work !== undefined);
  const position = (id: string): number => roomOrder.findIndex((room) => room.id === id);
  roomEntries.sort((a, b) => position(a.id) - position(b.id));
  return roomEntries.map((entry) => ({
    id: entry.id,
    name: entry.data.name,
    description: entry.data.description,
    works: works.filter((work) => work.room === entry.id),
  }));
}

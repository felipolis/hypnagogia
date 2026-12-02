/**
 * The Atelier's Rust side, as the interface calls it: one function per command
 * in `src-tauri/src/commands.rs`, and the events it sends.
 */
import { invoke } from '@tauri-apps/api/core';
import { listen, type UnlistenFn } from '@tauri-apps/api/event';

import {
  currentSettings,
  type DreamSettings,
  type EngineEvent,
  type SavedSettings,
} from './engine';

/** How far preparing the atelier has come (`install::Progress`). */
export type InstallProgress =
  | { stage: 'uv'; doneBytes: number; totalBytes: number | null }
  | { stage: 'engine'; line: string }
  | { stage: 'ready' }
  | { stage: 'failed'; message: string };

export interface Ticket {
  id: string;
  folder: string;
}

export interface SavedDream {
  id: string;
  folder: string;
  image: string;
  video: string;
  recipe: { settings: DreamSettings; width: number; height: number; finalLoss: number };
}

export interface Settings {
  dreamsFolder: string;
  defaultDreamsFolder: boolean;
  /** Why the saved settings could not be read; the defaults are in use until new ones are saved. */
  unreadable: string | null;
}

export interface AvailableUpdate {
  version: string;
}

/** The web pages the Atelier links to (`links::Link`); their addresses live in Rust. */
export type Link = 'website' | 'repository';

/** A kind of model, each kept in its own folder (`models::Kind`). */
export type ModelKind = 'vqgan' | 'clip';

/** An entry of a kind's folder of downloaded models (`models::Downloaded`). */
export interface DownloadedModel {
  kind: ModelKind;
  /** A model's id in the catalog, or whatever else the folder holds. */
  name: string;
  bytes: number;
  /** Whether its download stopped midway; the next dream that needs it resumes it. */
  partial: boolean;
}

export const isInstalled = (): Promise<boolean> => invoke('is_installed');
export const installEngine = (): Promise<void> => invoke('install_engine');
export const startEngine = (): Promise<void> => invoke('start_engine');

export const dream = (prompt: string, settings: DreamSettings): Promise<Ticket> =>
  invoke('dream', { prompt, settings });
export const cancelDream = (id: string): Promise<void> => invoke('cancel_dream', { id });
/** A saved dream as `list_dreams` returns it: its recipe as whichever engine saved it. */
interface StoredDream extends Omit<SavedDream, 'recipe'> {
  recipe: Omit<SavedDream['recipe'], 'settings'> & { settings: SavedSettings };
}

export async function listDreams(): Promise<SavedDream[]> {
  return withCurrentSettings(await invoke<StoredDream[]>('list_dreams'));
}

function withCurrentSettings(dreams: StoredDream[]): SavedDream[] {
  return dreams.map((saved) => ({
    ...saved,
    recipe: { ...saved.recipe, settings: currentSettings(saved.recipe.settings) },
  }));
}

/** Moves a saved dream's folder to the system's trash; resolves to the dreams left. */
export async function trashDream(folder: string): Promise<SavedDream[]> {
  return withCurrentSettings(await invoke<StoredDream[]>('trash_dream', { folder }));
}

/** Shows a file or folder of a dream; anything outside the dreams folder is refused. */
export const reveal = (path: string): Promise<void> => invoke('reveal', { path });
export const revealLogs = (): Promise<void> => invoke('reveal_logs');
export const openLink = (link: Link): Promise<void> => invoke('open_link', { link });

export const listModels = (): Promise<DownloadedModel[]> => invoke('list_models');
/** Removes a downloaded model; resolves to what is left. */
export const removeModel = (kind: ModelKind, name: string): Promise<DownloadedModel[]> =>
  invoke('remove_model', { kind, name });

export const getSettings = (): Promise<Settings> => invoke('get_settings');
/** Asks the user for a dreams folder; null when they close the dialog without choosing. */
export const chooseDreamsFolder = (): Promise<Settings | null> => invoke('choose_dreams_folder');
/** Goes back to the default dreams folder, replacing settings that could not be read. */
export const useDefaultDreamsFolder = (): Promise<Settings> => invoke('use_default_dreams_folder');

export const checkForUpdate = (): Promise<AvailableUpdate | null> => invoke('check_for_update');
export const installUpdate = (): Promise<void> => invoke('install_update');

export const onInstall = (handle: (progress: InstallProgress) => void): Promise<UnlistenFn> =>
  listen<InstallProgress>('install', (event) => {
    handle(event.payload);
  });

export const onEngine = (handle: (event: EngineEvent) => void): Promise<UnlistenFn> =>
  listen<EngineEvent>('engine', (event) => {
    handle(event.payload);
  });

export const onEngineStopped = (handle: () => void): Promise<UnlistenFn> =>
  listen('engine-stopped', () => {
    handle();
  });

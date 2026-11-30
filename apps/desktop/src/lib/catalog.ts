/**
 * The models a dream can use, from the engine's catalog: the single list of
 * them, shipped with the engine the Atelier installs.
 */
import catalog from '$engine/catalog.json';

export interface Model {
  id: string;
  name: string;
}

export interface Vqgan extends Model {
  /** What it learned to paint from: "ImageNet". */
  trainedOn: string;
}

export interface Perceptor extends Model {
  /** "2021-07": the month OpenAI published it. */
  released: string;
}

export const vqgans: readonly Vqgan[] = catalog.vqgans;
export const perceptors: readonly Perceptor[] = catalog.perceptors;
export const defaults: { vqgan: string; perceptor: string } = catalog.defaults;

/** A model's name, from its id; the id itself for a model the catalog no longer has. */
export function modelName(models: readonly Model[], id: string): string {
  return models.find((model) => model.id === id)?.name ?? id;
}

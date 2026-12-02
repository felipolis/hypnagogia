/**
 * How the settings show the models on disk: each model the catalog names on its own line, and
 * everything else (an earlier version's downloads, leftovers of one that stopped) together.
 */
import { perceptors, vqgans } from '$lib/catalog';
import type { DownloadedModel } from '$lib/ipc';

/** A model the catalog names, as the settings list it. */
export interface NamedModel {
  model: DownloadedModel;
  /** "ImageNet 16384, a painter", "RN50, a critic, partly downloaded" */
  label: string;
}

export interface ModelsOnDisk {
  named: NamedModel[];
  /** Everything in the models' folders that is not a model of the catalog. */
  leftovers: DownloadedModel[];
}

export function modelsOnDisk(downloaded: readonly DownloadedModel[]): ModelsOnDisk {
  const named: NamedModel[] = [];
  const leftovers: DownloadedModel[] = [];
  for (const model of downloaded) {
    const [models, role] =
      model.kind === 'vqgan' ? [vqgans, 'a painter'] : [perceptors, 'a critic'];
    const entry = models.find((known) => known.id === model.name);
    if (entry) {
      const label = `${entry.name}, ${role}`;
      named.push({ model, label: model.partial ? `${label}, partly downloaded` : label });
    } else {
      leftovers.push(model);
    }
  }
  return { named, leftovers };
}

export function totalBytes(models: readonly DownloadedModel[]): number {
  return models.reduce((total, model) => total + model.bytes, 0);
}

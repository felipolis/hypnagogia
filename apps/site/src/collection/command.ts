/**
 * The engine's command line that dreams a work's recipe again, run the way the README runs
 * it: from the engine's folder, through uv. Every setting is written out, defaults included,
 * so the command dreams the same image even if the engine's defaults change.
 */
import type { Recipe } from './recipe';

/** Where the dream is saved, inside the engine's folder. */
const OUT = 'dream';
const CONTINUATION = ' \\\n  ';

/** A word a POSIX shell reads as is: inside single quotes only the quote itself is special. */
function quoted(word: string): string {
  return `'${word.replaceAll("'", `'\\''`)}'`;
}

export function dreamCommand(recipe: Recipe): string {
  // The initial image is left out: no work in the collection has one, so its weight does
  // nothing either.
  const dream = [
    `uv run hypnagogia dream ${quoted(recipe.prompts.join(' | '))}`,
    `--vqgan ${recipe.vqgan} --perceptor ${recipe.perceptors.join(' ')}`,
    `--size ${String(recipe.width)}x${String(recipe.height)} --iterations ${String(recipe.iterations)}`,
    `--step-size ${String(recipe.stepSize)} --cutouts ${String(recipe.cutouts)} --cut-power ${String(recipe.cutPower)}`,
    `--seed ${String(recipe.seed)} --out ${OUT}`,
  ].join(CONTINUATION);
  return `cd engine\n${dream}`;
}

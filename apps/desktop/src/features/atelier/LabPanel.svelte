<!--
  The lab: every setting of the 2021 notebooks, each with what it does, so nobody has to
  guess as people did then.
-->
<script lang="ts">
  import { faXmark } from '@fortawesome/free-solid-svg-icons';
  import { open } from '@tauri-apps/plugin-dialog';

  import { perceptors, vqgans } from '$lib/catalog';
  import Icon from '$lib/ui/Icon.svelte';

  import { defaultLab } from './recipe';
  import type { Studio } from './studio.svelte';

  interface Props {
    studio: Studio;
  }

  const { studio }: Props = $props();

  /**
   * The finest steps the fields move in; the engine takes any value within its bounds. Step
   * size and cut power have no `min`: theirs is above 0, which an inclusive `min` cannot say.
   */
  const STEP_SIZE_STEP = 0.01;
  const CUT_POWER_STEP = 0.1;
  const INIT_WEIGHT_STEP = 0.05;
  /** A fresh seed is any 32-bit number, like the ones the engine picks itself. */
  const SEED_LIMIT = 2 ** 32;
  const IMAGE_EXTENSIONS = ['png', 'jpg', 'jpeg', 'webp'];

  const lab = $derived(studio.lab);
  const guide = $derived(studio.guide);
  const locked = $derived(studio.dreaming);

  /** Adds or removes a critic, keeping the catalog's order; the last one cannot leave. */
  function toggleCritic(id: string): void {
    if (!studio.lab) {
      return;
    }
    const current = studio.lab.perceptors;
    const judging = current.includes(id)
      ? current.filter((critic) => critic !== id)
      : [...current, id];
    if (judging.length > 0) {
      studio.lab.perceptors = perceptors
        .map((model) => model.id)
        .filter((model) => judging.includes(model));
    }
  }

  /** Fixes a fresh seed, or goes back to a new one every dream. */
  function toggleSeed(): void {
    if (!studio.lab) {
      return;
    }
    if (studio.lab.fixedSeed) {
      studio.lab.fixedSeed = false;
    } else {
      studio.lab.fixedSeed = true;
      studio.lab.seed = Math.floor(Math.random() * SEED_LIMIT);
    }
  }

  async function chooseImage(): Promise<void> {
    const path = await open({
      multiple: false,
      directory: false,
      filters: [{ name: 'Images', extensions: IMAGE_EXTENSIONS }],
    });
    if (studio.lab && path !== null) {
      studio.lab.initImage = path;
    }
  }

  /** Why the last attempt to choose a starting image failed, until the next one. */
  let pickFailure: string | null = $state(null);

  function pickImage(): void {
    pickFailure = null;
    chooseImage().catch((error: unknown) => {
      pickFailure = `Could not choose a picture: ${String(error)}`;
    });
  }

  function startFromNoise(): void {
    if (studio.lab) {
      studio.lab.initImage = null;
    }
  }

  function reset(): void {
    if (guide) {
      studio.lab = defaultLab(guide, studio.device);
    }
  }

  const fileName = (path: string): string => path.split(/[\\/]/).at(-1) ?? path;
</script>

{#if lab && guide}
  <aside class="lab">
    <header>
      <p class="eyebrow">Lab mode</p>
      <button class="close" type="button" onclick={() => (studio.labOpen = false)}>
        <Icon icon={faXmark} label="Close the lab" />
      </button>
    </header>

    <fieldset disabled={locked}>
      <label>
        <span class="name">Painter</span>
        <select bind:value={lab.vqgan}>
          {#each vqgans as model (model.id)}
            <option value={model.id}>{model.name}</option>
          {/each}
        </select>
        <span class="hint">Which VQGAN paints, and so the texture of the dream.</span>
      </label>

      <fieldset class="field critics">
        <legend class="name">Critics</legend>
        <div class="options">
          {#each perceptors as model (model.id)}
            {@const judging = lab.perceptors.includes(model.id)}
            <label class="option">
              <input
                type="checkbox"
                checked={judging}
                disabled={judging && lab.perceptors.length === 1}
                onchange={() => {
                  toggleCritic(model.id);
                }}
              />
              {model.name}
            </label>
          {/each}
        </div>
        <span class="hint">
          Which CLIPs judge, together. Each adds memory, and the larger ones need much more.
        </span>
      </fieldset>

      <label>
        <span class="name">Iterations</span>
        <input
          type="number"
          min={guide.iterations.minimum}
          max={guide.iterations.maximum}
          bind:value={lab.iterations}
        />
        <span class="hint">How many nudges. More lets the image settle further.</span>
      </label>

      <label>
        <span class="name">Step size</span>
        <input
          type="number"
          max={guide.maxStepSize}
          step={STEP_SIZE_STEP}
          bind:value={lab.stepSize}
        />
        <span class="hint">How far each nudge goes. Bigger steps dream faster and wilder.</span>
      </label>

      <label>
        <span class="name">Cutouts</span>
        <input
          type="number"
          min={guide.cutouts.minimum}
          max={guide.cutouts.maximum}
          bind:value={lab.cutouts}
        />
        <span class="hint">
          How many crops CLIP judges at each step. More is steadier, and slower.
        </span>
      </label>

      <label>
        <span class="name">Cut power</span>
        <input
          type="number"
          max={guide.maxCutPower}
          step={CUT_POWER_STEP}
          bind:value={lab.cutPower}
        />
        <span class="hint">Above 1, the crops are smaller, and details multiply.</span>
      </label>

      <div class="field">
        <span class="name">Seed</span>
        {#if lab.fixedSeed}
          <input type="number" min="0" bind:value={lab.seed} aria-label="Seed" />
        {:else}
          <span class="value">A new one every dream</span>
        {/if}
        <button class="link" type="button" onclick={toggleSeed}>
          {lab.fixedSeed ? 'Use a new one every dream' : 'Fix a seed'}
        </button>
        <span class="hint">
          Where the noise starts. The same recipe and seed dream the same image.
        </span>
      </div>

      <div class="field">
        <span class="name">Starting image</span>
        {#if lab.initImage === null}
          <button class="link" type="button" onclick={pickImage}>Choose a picture…</button>
          {#if pickFailure !== null}
            <span class="failure selectable" role="alert">{pickFailure}</span>
          {/if}
        {:else}
          <span class="value selectable">{fileName(lab.initImage)}</span>
          <button class="link" type="button" onclick={startFromNoise}>
            Start from noise instead
          </button>
          <label class="weight">
            <span class="name">Its weight</span>
            <input type="number" min="0" step={INIT_WEIGHT_STEP} bind:value={lab.initWeight} />
          </label>
        {/if}
        <span class="hint">Begin from a picture; its weight keeps the dream close to it.</span>
      </div>
    </fieldset>

    <button class="button button-quiet" type="button" onclick={reset} disabled={locked}>
      Back to the starting settings
    </button>
  </aside>
{/if}

<style>
  .lab {
    display: grid;
    align-content: start;
    gap: var(--space-6);
    padding: var(--space-6);
    overflow-y: auto;
    border-left: var(--border-width) solid var(--color-line);
  }

  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .close {
    padding: var(--space-2);
    border: none;
    background: none;
    color: var(--color-text-faint);
    cursor: pointer;
  }

  .close:hover {
    color: var(--color-text);
  }

  fieldset {
    display: grid;
    gap: var(--space-5);
    margin: 0;
    padding: 0;
    border: none;
  }

  label,
  .field {
    display: grid;
    gap: var(--space-1);
  }

  .name {
    font-weight: var(--weight-semibold);
  }

  .hint {
    font-size: var(--text-xs);
    color: var(--color-text-faint);
  }

  .value {
    color: var(--color-text-muted);
  }

  select,
  input[type='number'] {
    padding: var(--space-2) var(--space-3);
    border: var(--border-width) solid var(--color-line-strong);
    border-radius: var(--radius-sm);
    background: var(--color-surface);
    font-variant-numeric: tabular-nums;
  }

  .link {
    justify-self: start;
    padding: 0;
    border: none;
    background: none;
    color: var(--color-amber);
    font-size: var(--text-sm);
    cursor: pointer;
  }

  .failure {
    font-size: var(--text-sm);
    color: var(--color-amber);
  }

  .weight {
    margin-top: var(--space-2);
  }

  /* A legend is laid out apart from its fieldset's grid, so it keeps its own spacing. */
  .critics legend {
    margin-bottom: var(--space-1);
    padding: 0;
  }

  .options {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--space-1) var(--space-3);
  }

  .option {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    font-size: var(--text-sm);
    cursor: pointer;
  }

  .option input {
    accent-color: var(--color-amber);
  }
</style>

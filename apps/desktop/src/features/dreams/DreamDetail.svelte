<!--
  One saved dream, whole: its video forming, its recipe, and the ways on from it.
-->
<script lang="ts">
  import { faFolderOpen, faXmark } from '@fortawesome/free-solid-svg-icons';
  import { convertFileSrc } from '@tauri-apps/api/core';

  import { modelName, perceptors, vqgans } from '$lib/catalog';
  import * as ipc from '$lib/ipc';
  import Icon from '$lib/ui/Icon.svelte';

  interface Props {
    saved: ipc.SavedDream;
    onclose: () => void;
    ondreamagain: () => void;
  }

  const { saved, onclose, ondreamagain }: Props = $props();

  let dialog: HTMLDialogElement | undefined = $state();
  const settings = $derived(saved.recipe.settings);
  const critics = $derived(settings.perceptors.map((id) => modelName(perceptors, id)));
  const rows = $derived([
    ['Painter', modelName(vqgans, settings.vqgan)],
    // One critic per line: a name like "ViT-B/16" would otherwise break at its hyphen.
    [critics.length > 1 ? 'Critics' : 'Critic', critics.join('\n')],
    ['Size', `${String(saved.recipe.width)} × ${String(saved.recipe.height)}`],
    ['Iterations', String(settings.iterations)],
    ['Step size', String(settings.stepSize)],
    ['Cutouts', String(settings.cutouts)],
    ['Cut power', String(settings.cutPower)],
    ['Seed', String(settings.seed)],
  ]);

  $effect(() => {
    dialog?.showModal();
  });

  function revealDream(): void {
    ipc.reveal(saved.folder).catch((error: unknown) => {
      console.error('Could not show the dream in its folder.', error);
    });
  }
</script>

<dialog bind:this={dialog} {onclose} aria-labelledby="dream-title">
  <button class="close" type="button" onclick={() => dialog?.close()}>
    <Icon icon={faXmark} label="Close" />
  </button>
  <video src={convertFileSrc(saved.video)} controls autoplay loop muted playsinline></video>
  <div class="about">
    <h2 id="dream-title" class="selectable">{settings.prompts.join(' | ')}</h2>
    <dl>
      {#each rows as [label, value] (label)}
        <div>
          <dt>{label}</dt>
          <dd class="selectable">{value}</dd>
        </div>
      {/each}
    </dl>
    <div class="actions">
      <button class="button button-action" type="button" onclick={ondreamagain}>
        Dream it again
      </button>
      <button class="button button-quiet" type="button" onclick={revealDream}>
        <Icon icon={faFolderOpen} /> Show in folder
      </button>
    </div>
  </div>
</dialog>

<style>
  /* The design system's reset takes every margin away, the one that centres a dialog too. */
  dialog {
    margin: auto;
  }

  dialog[open] {
    display: grid;
    grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
    align-items: center;
    gap: var(--space-10);
    width: min(100% - 2 * var(--space-12), var(--page-width));
    padding: var(--space-10);
    border: var(--border-width) solid var(--color-line);
    border-radius: var(--radius-lg);
    background: var(--color-night);
    color: var(--color-text);
  }

  dialog::backdrop {
    background: var(--color-night-veil);
    backdrop-filter: blur(var(--blur-veil));
  }

  .close {
    position: absolute;
    top: var(--space-4);
    right: var(--space-4);
    padding: var(--space-2);
    border: none;
    background: none;
    color: var(--color-text-faint);
    cursor: pointer;
  }

  video {
    width: 100%;
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-artwork);
  }

  .about {
    display: grid;
    gap: var(--space-6);
  }

  h2 {
    font-size: var(--text-2xl);
    font-style: italic;
  }

  dl {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: var(--space-4) var(--space-6);
  }

  dt {
    font-size: var(--text-sm);
    color: var(--color-text-faint);
  }

  dd {
    margin: 0;
    font-variant-numeric: tabular-nums;
    white-space: pre-line;
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
  }
</style>

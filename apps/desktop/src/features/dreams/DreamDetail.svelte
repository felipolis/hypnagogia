<!--
  One saved dream, whole: its video forming, its recipe, and the ways on from it.
-->
<script lang="ts">
  import { faRotateRight, faTrashCan, faXmark } from '@fortawesome/free-solid-svg-icons';
  import { convertFileSrc } from '@tauri-apps/api/core';

  import { modelName, perceptors, vqgans } from '$lib/catalog';
  import { fileName } from '$lib/format';
  import type * as ipc from '$lib/ipc';
  import Icon from '$lib/ui/Icon.svelte';
  import RevealButton from '$lib/ui/RevealButton.svelte';

  import { dreamedAt, dreamTitle } from './labels';

  interface Props {
    saved: ipc.SavedDream;
    onclose: () => void;
    ondreamagain: () => void;
    /** Moves the dream to the trash; rejects with why it could not. */
    ontrash: () => Promise<void>;
  }

  const { saved, onclose, ondreamagain, ontrash }: Props = $props();

  // The interface speaks English, so its dates do too, whatever the system's language.
  const LOCALE = 'en';
  const began = $derived(dreamedAt(saved));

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
    ...(settings.initImage === null
      ? []
      : [
          [
            'Starting image',
            `${fileName(settings.initImage)}, weight ${String(settings.initWeight)}`,
          ],
        ]),
  ]);

  /** Whether the user is asked to confirm moving the dream to the trash. */
  let confirming = $state(false);
  let trashFailure: string | null = $state(null);

  function trash(): void {
    trashFailure = null;
    ontrash().catch((error: unknown) => {
      trashFailure = `Could not move the dream to the trash: ${String(error)}`;
    });
  }

  /** A click on the veil around the dialog, not on the dialog, closes it. */
  function onclick(event: MouseEvent): void {
    if (event.target === dialog) {
      dialog.close();
    }
  }

  $effect(() => {
    dialog?.showModal();
  });
</script>

<!-- Escape and the close button close it from the keyboard: the click on the veil is extra. -->
<dialog bind:this={dialog} {onclose} {onclick} aria-labelledby="dream-title">
  <button class="close" type="button" title="Close" onclick={() => dialog?.close()}>
    <Icon icon={faXmark} label="Close" />
  </button>
  <video src={convertFileSrc(saved.video)} controls autoplay loop muted playsinline></video>
  <div class="about">
    <div class="heading">
      <h2 id="dream-title" class="selectable">{dreamTitle(saved)}</h2>
      {#if began}
        <p class="began">
          <time datetime={began.toISOString()}>
            {began.toLocaleString(LOCALE, { dateStyle: 'long', timeStyle: 'short' })}
          </time>
        </p>
      {/if}
    </div>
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
        <Icon icon={faRotateRight} /> Dream it again
      </button>
      <RevealButton folder={saved.folder} look="button" />
      {#if !confirming}
        <button class="button button-quiet" type="button" onclick={() => (confirming = true)}>
          <Icon icon={faTrashCan} /> Delete…
        </button>
      {/if}
    </div>
    {#if confirming}
      <div class="confirm" role="group" aria-label="Delete this dream">
        <p>Move this dream's folder, its image, video and recipe, to the trash?</p>
        <div class="actions">
          <button class="button button-action" type="button" onclick={trash}>
            <Icon icon={faTrashCan} /> Move to the trash
          </button>
          <button class="button button-quiet" type="button" onclick={() => (confirming = false)}>
            Keep it
          </button>
        </div>
        {#if trashFailure !== null}
          <p class="failure selectable" role="alert">{trashFailure}</p>
        {/if}
      </div>
    {/if}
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

  /* As tall as the window allows, whatever the dream's shape. */
  video {
    width: 100%;
    max-height: calc(100dvh - 2 * var(--space-24));
    object-fit: contain;
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-artwork);
  }

  .about {
    display: grid;
    gap: var(--space-6);
  }

  .heading {
    display: grid;
    gap: var(--space-1);
  }

  h2 {
    font-size: var(--text-2xl);
    font-style: italic;
  }

  .began {
    font-size: var(--text-sm);
    color: var(--color-text-faint);
  }

  .confirm {
    display: grid;
    gap: var(--space-3);
    padding: var(--space-4);
    border: var(--border-width) solid var(--color-line-strong);
    border-radius: var(--radius-md);
  }

  .failure {
    font-size: var(--text-sm);
    color: var(--color-amber);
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

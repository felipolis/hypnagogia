<!--
  The dreams of this session in a row, oldest first: the ones finished or failed, the one under
  way, and the ones waiting their turn. Picking one shows it on the stage; a waiting or forming
  dream can be let go from here.
-->
<script lang="ts">
  import { faXmark } from '@fortawesome/free-solid-svg-icons';
  import { convertFileSrc } from '@tauri-apps/api/core';

  import { percent } from '$lib/format';
  import Icon from '$lib/ui/Icon.svelte';

  import type { Dream } from './session';
  import type { Studio } from './studio.svelte';

  interface Props {
    studio: Studio;
  }

  const { studio }: Props = $props();

  const onStage = $derived(studio.current);
  const underWay = $derived(studio.underWay);
  const waiting = $derived(studio.waiting);
  // A single dream is all on the stage already; the row starts with a second.
  const shown = $derived(studio.dreams.length > 1);
  // Keys alone, so the row scrolls when the dream changes, not at every step it takes.
  const newest = $derived(studio.dreams.at(-1)?.key ?? null);
  const underWayKey = $derived(underWay?.key ?? null);

  let row: HTMLElement | undefined = $state();

  /** Scrolls the row just enough to show a dream's card, when the row hides any of it. */
  function bringIntoView(key: number | null): void {
    const card = key === null ? null : row?.querySelector(`[data-key="${String(key)}"]`);
    if (!row || !card) {
      return;
    }
    const box = card.getBoundingClientRect();
    const view = row.getBoundingClientRect();
    const by = box.left < view.left ? box.left - view.left : Math.max(0, box.right - view.right);
    if (by !== 0) {
      const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
      row.scrollBy({ left: by, behavior: still ? 'instant' : 'smooth' });
    }
  }

  // The dream just asked for, then the one the engine turns to, are never left out of sight.
  $effect(() => {
    bringIntoView(newest);
  });
  $effect(() => {
    bringIntoView(underWayKey);
  });

  function status(dream: Dream): string {
    switch (dream.phase) {
      case 'requesting':
        return 'Asking…';
      case 'waiting':
        if (dream.key !== underWay?.key) {
          return `${String(waiting.indexOf(dream) + 1)} in line`;
        }
        return dream.download ? 'Downloading a model' : 'Waking';
      case 'dreaming':
        return percent(dream.iteration, dream.iterations);
      case 'cancelling':
        return 'Letting go…';
      case 'done':
        return 'Dreamed';
      case 'failed':
        return 'Failed';
    }
  }

  function picture(dream: Dream): string | null {
    return dream.image ? convertFileSrc(dream.image) : dream.preview;
  }

  /** Picking the dream under way follows it, and the ones after it, on the stage. */
  function pick(dream: Dream): void {
    studio.pick(dream.key === underWay?.key ? null : dream);
  }
</script>

{#if shown}
  <section class="queue" aria-label="This session's dreams" bind:this={row}>
    <ol>
      {#each studio.dreams as dream (dream.key)}
        {@const image = picture(dream)}
        {@const stoppable = dream.phase === 'waiting' || dream.phase === 'dreaming'}
        <li class:failed={dream.phase === 'failed'} data-key={dream.key}>
          <button
            class="dream"
            type="button"
            aria-pressed={dream.key === onStage?.key}
            onclick={() => {
              pick(dream);
            }}
          >
            {#if image}
              <img src={image} alt="" />
            {:else}
              <span class="forming" aria-hidden="true"></span>
            {/if}
            <span class="prompt">{dream.prompt}</span>
            <span class="status">{status(dream)}</span>
          </button>
          {#if stoppable}
            <button
              class="stop"
              type="button"
              onclick={() => {
                void studio.cancel(dream);
              }}
            >
              <Icon
                icon={faXmark}
                label={dream.phase === 'dreaming'
                  ? `Stop “${dream.prompt}”`
                  : `Take “${dream.prompt}” out of the queue`}
              />
            </button>
          {/if}
        </li>
      {/each}
    </ol>
  </section>
{/if}

<style>
  .queue {
    --queue-card: 14rem;
    --queue-thumb: 2.75rem;
    margin: 0 var(--space-8) var(--space-4);
    padding-bottom: var(--space-2);
    overflow-x: auto;
    /* The row's scrollbar shows only while it is pointed at or holds the focus: the cards cut
       at its edge already say there is more. */
    scrollbar-color: transparent transparent;
  }

  .queue:hover,
  .queue:focus-within {
    scrollbar-color: var(--color-scrollbar-thumb) var(--color-scrollbar-track);
  }

  ol {
    display: flex;
    gap: var(--space-3);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    position: relative;
    flex: none;
  }

  .dream {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    grid-template-rows: auto auto;
    column-gap: var(--space-3);
    align-items: center;
    width: var(--queue-card);
    padding: var(--space-2);
    padding-right: var(--space-8);
    border: var(--border-width) solid var(--color-line);
    border-radius: var(--radius-md);
    background: var(--color-surface);
    text-align: left;
    cursor: pointer;
    transition: border-color var(--duration-fast) ease;
  }

  .dream:hover,
  .dream[aria-pressed='true'] {
    border-color: var(--color-amber);
  }

  img,
  .forming {
    grid-row: span 2;
    width: var(--queue-thumb);
    height: var(--queue-thumb);
    border-radius: var(--radius-sm);
    object-fit: cover;
  }

  .forming {
    background: var(--glow-candle), var(--glow-moon), var(--color-night);
  }

  .prompt {
    overflow: hidden;
    font-family: var(--font-display);
    font-style: italic;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .status {
    font-size: var(--text-xs);
    font-variant-numeric: tabular-nums;
    color: var(--color-text-faint);
  }

  .failed .status {
    color: var(--color-amber);
  }

  .stop {
    position: absolute;
    top: var(--space-1);
    right: var(--space-1);
    padding: var(--space-1);
    border: none;
    background: none;
    color: var(--color-text-faint);
    cursor: pointer;
  }

  .stop:hover {
    color: var(--color-text);
  }
</style>

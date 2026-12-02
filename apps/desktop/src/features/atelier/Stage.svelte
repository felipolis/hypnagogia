<!--
  Where the dream forms: empty and inviting at first, then the image as it stands at every
  iteration, then the finished dream.
-->
<script lang="ts">
  import { convertFileSrc } from '@tauri-apps/api/core';

  import { percent } from '$lib/format';
  import RevealButton from '$lib/ui/RevealButton.svelte';

  import type { Studio } from './studio.svelte';

  interface Props {
    studio: Studio;
  }

  const { studio }: Props = $props();

  /** Prompts from the collection, to start from. */
  const SUGGESTIONS = [
    'an owl with galaxies for eyes',
    'a cathedral made of coral',
    'an island floating on a sea of clouds',
  ];

  const current = $derived(studio.current);
  const picture = $derived(
    current?.image ? convertFileSrc(current.image) : (current?.preview ?? null),
  );
  const done = $derived(current ? current.iteration / current.iterations : 0);

  const WAKING = 'Waking the painter and the critic…';
  const LETTING_GO = 'Letting it go…';

  /**
   * What screen readers hear: the dream's phase, which changes a handful of times, never the
   * iteration or the download's progress, which change every moment.
   */
  const announcement = $derived.by(() => {
    if (!current) {
      return '';
    }
    switch (current.phase) {
      case 'requesting':
      case 'waiting':
        return current.download ? 'Downloading the painter' : WAKING;
      case 'dreaming':
        return 'The dream is forming.';
      case 'cancelling':
        return LETTING_GO;
      case 'done':
        return `Dreamed with seed ${String(current.seed)}`;
      case 'failed':
        return current.failure ?? '';
    }
  });
</script>

<p class="visually-hidden" aria-live="polite">{announcement}</p>
<section class="stage">
  {#if !current}
    <div class="empty">
      <h1>What will you <em>dream</em>?</h1>
      <p>Write a few words below, or begin with one of these.</p>
      <ul>
        {#each SUGGESTIONS as suggestion (suggestion)}
          <li>
            <button type="button" onclick={() => (studio.text = suggestion)}>{suggestion}</button>
          </li>
        {/each}
      </ul>
    </div>
  {:else}
    <figure>
      <div class="frame" style:--ratio={current.width / current.height}>
        {#if picture}
          <img src={picture} alt={current.prompt} />
        {:else}
          <div class="forming" aria-hidden="true"></div>
        {/if}
      </div>
      <figcaption>
        <span class="prompt selectable">{current.prompt}</span>
        <span class="status">
          {#if current.phase === 'requesting' || current.phase === 'waiting'}
            {current.download
              ? `Downloading the painter, ${percent(current.download.doneBytes, current.download.totalBytes)}`
              : WAKING}
          {:else if current.phase === 'dreaming'}
            iteration {current.iteration} of {current.iterations}
          {:else if current.phase === 'cancelling'}
            {LETTING_GO}
          {:else if current.phase === 'done'}
            Dreamed with seed {current.seed}
            {#if current.ticket}
              <RevealButton folder={current.ticket.folder} look="link" />
            {/if}
          {:else}
            <span class="failure selectable">{current.failure}</span>
          {/if}
        </span>
        {#if current.phase === 'dreaming'}
          <span
            class="progress"
            role="progressbar"
            aria-label="Iterations"
            aria-valuemin={0}
            aria-valuemax={current.iterations}
            aria-valuenow={current.iteration}
            style:--done={done}
          ></span>
        {/if}
      </figcaption>
    </figure>
  {/if}
</section>

<style>
  .stage {
    display: grid;
    place-items: center;
    min-height: 0;
    padding: var(--space-8) var(--space-12);
  }

  .empty {
    display: grid;
    justify-items: center;
    gap: var(--space-5);
    text-align: center;
  }

  h1 {
    font-size: var(--text-3xl);
  }

  .empty p {
    color: var(--color-text-muted);
  }

  .empty ul {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: var(--space-3);
    padding: 0;
    list-style: none;
  }

  .empty button {
    padding: var(--space-2) var(--space-5);
    border: var(--border-width) solid var(--color-line-strong);
    border-radius: var(--radius-full);
    background: none;
    font-family: var(--font-display);
    font-size: var(--text-lg);
    font-style: italic;
    color: var(--color-text-muted);
    cursor: pointer;
    transition:
      color var(--duration-fast) ease,
      border-color var(--duration-fast) ease;
  }

  .empty button:hover {
    border-color: var(--color-amber);
    color: var(--color-text);
  }

  figure {
    display: grid;
    justify-items: center;
    gap: var(--space-4);
    width: 100%;
    height: 100%;
    min-height: 0;
    grid-template-rows: minmax(0, 1fr) auto;
  }

  /* The dream takes as much of the stage as its shape allows. */
  .frame {
    display: grid;
    place-items: center;
    width: 100%;
    height: 100%;
    min-height: 0;
    container-type: size;
  }

  .frame img,
  .forming {
    width: min(100cqw, 100cqh * var(--ratio));
    aspect-ratio: var(--ratio);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-artwork);
  }

  /* Before the first step there is nothing to show but a breathing glow. */
  .forming {
    background: var(--glow-candle), var(--glow-moon), var(--color-surface);
    animation: stage-breathe var(--duration-dawn) ease-in-out infinite alternate;
  }

  @keyframes stage-breathe {
    from {
      opacity: var(--opacity-disabled);
    }
  }

  figcaption {
    display: grid;
    justify-items: center;
    gap: var(--space-2);
    width: min(100%, var(--text-width));
    text-align: center;
  }

  .prompt {
    font-family: var(--font-display);
    font-size: var(--text-xl);
    font-style: italic;
  }

  .status {
    display: inline-flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: center;
    gap: var(--space-4);
    font-size: var(--text-sm);
    font-variant-numeric: tabular-nums;
    color: var(--color-text-faint);
  }

  .failure {
    color: var(--color-amber);
  }

  .progress {
    width: 100%;
    height: var(--space-px);
    border-radius: var(--radius-full);
    background: linear-gradient(var(--color-amber), var(--color-amber)) 0 0 /
      calc(var(--done) * 100%) 100% no-repeat var(--color-line);
  }
</style>

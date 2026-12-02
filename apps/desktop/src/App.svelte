<!--
  The Atelier's window: preparing it on the first run, then the atelier itself, the user's
  dreams and the settings, under one header.
-->
<script lang="ts">
  import type { IconDefinition } from '@fortawesome/fontawesome-common-types';
  import { faGear, faImages, faPalette } from '@fortawesome/free-solid-svg-icons';
  import { onMount, tick } from 'svelte';

  import Atelier from '$features/atelier/Atelier.svelte';
  import { focusById, PROMPT_ID } from '$features/atelier/focus';
  import { Studio } from '$features/atelier/studio.svelte';
  import Dreams from '$features/dreams/Dreams.svelte';
  import Settings from '$features/settings/Settings.svelte';
  import Setup from '$features/setup/Setup.svelte';
  import { deviceLabel, percent } from '$lib/format';
  import * as ipc from '$lib/ipc';
  import Icon from '$lib/ui/Icon.svelte';

  import moon from '../src-tauri/icons/128x128.png';

  /** The moon beside the name, in CSS pixels. */
  const MARK_SIZE = 28;

  type View = 'atelier' | 'dreams' | 'settings';

  const VIEWS: { id: View; label: string; icon: IconDefinition }[] = [
    { id: 'atelier', label: 'Atelier', icon: faPalette },
    { id: 'dreams', label: 'My dreams', icon: faImages },
    { id: 'settings', label: 'Settings', icon: faGear },
  ];

  let phase: 'checking' | 'setup' | 'open' = $state('checking');
  let view: View = $state('atelier');
  let problem: string | null = $state(null);
  const studio = new Studio();

  onMount(() => {
    ipc
      .isInstalled()
      .then((installed) => {
        phase = installed ? 'open' : 'setup';
      })
      .catch((error: unknown) => {
        problem = String(error);
      });
  });

  $effect(() => {
    if (phase !== 'open') {
      return;
    }
    let stop: (() => void) | undefined;
    studio
      .wake()
      .then((unlisten) => {
        stop = unlisten;
      })
      .catch((error: unknown) => {
        problem = String(error);
      });
    return () => stop?.();
  });

  /** Back in the atelier with a saved dream's recipe, ready to be changed or dreamed. */
  async function dreamAgain(): Promise<void> {
    view = 'atelier';
    await tick();
    focusById(PROMPT_ID);
  }

  /** How far the dream under way has come, for the nav while another view is open. */
  const progress = $derived.by(() => {
    const dream = studio.underWay;
    if (!dream) {
      return null;
    }
    return dream.phase === 'dreaming' ? percent(dream.iteration, dream.iterations) : 'Starting';
  });
</script>

<div class="window">
  <header>
    <div class="brand">
      <img src={moon} alt="" width={MARK_SIZE} height={MARK_SIZE} />
      <span class="wordmark">Hypnagogia</span>
    </div>
    {#if phase === 'open'}
      <nav aria-label="Views">
        {#each VIEWS as item (item.id)}
          <button
            type="button"
            aria-current={view === item.id ? 'page' : undefined}
            onclick={() => (view = item.id)}
          >
            <Icon icon={item.icon} />
            {item.label}
            {#if item.id === 'atelier' && view !== 'atelier' && progress !== null}
              <span class="badge">{progress}</span>
            {/if}
          </button>
        {/each}
      </nav>
      <!-- The status alone: the atelier says why, beside Restart, under its prompt. -->
      <p class="engine" aria-live="polite">
        {#if studio.engine === 'waking'}
          Waking the engine…
        {:else if studio.engine === 'stopped'}
          <span class="stopped" title={studio.startFailure ?? undefined}>
            {studio.startFailure === null ? 'The engine stopped' : 'The engine could not start'}
          </span>
        {:else if studio.device}
          {deviceLabel(studio.device)}
        {/if}
      </p>
    {/if}
  </header>

  <main>
    {#if problem}
      <p class="problem selectable" role="alert">{problem}</p>
    {:else if phase === 'setup'}
      <Setup onready={() => (phase = 'open')} />
    {:else if phase === 'open'}
      {#if view === 'atelier'}
        <Atelier {studio} />
      {:else if view === 'dreams'}
        <Dreams {studio} ondreamagain={() => void dreamAgain()} />
      {:else}
        <Settings dreaming={studio.dreaming} />
      {/if}
    {/if}
  </main>
</div>

<style>
  .window {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    height: 100%;
  }

  header {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: var(--space-6);
    padding: var(--space-3) var(--space-6);
    border-bottom: var(--border-width) solid var(--color-line);
  }

  .brand {
    display: inline-flex;
    align-items: center;
    gap: var(--space-3);
  }

  .wordmark {
    font-family: var(--font-display);
    font-size: var(--text-xl);
    font-style: italic;
    font-weight: var(--weight-medium);
  }

  nav {
    display: flex;
    gap: var(--space-2);
  }

  nav button {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-2) var(--space-4);
    border: none;
    border-radius: var(--radius-full);
    background: none;
    color: var(--color-text-muted);
    cursor: pointer;
    transition:
      color var(--duration-fast) ease,
      background-color var(--duration-fast) ease;
  }

  nav button:hover {
    color: var(--color-text);
  }

  nav button[aria-current='page'] {
    background: var(--color-surface);
    color: var(--color-text);
  }

  .engine {
    justify-self: end;
    display: inline-flex;
    flex-wrap: wrap;
    justify-content: end;
    align-items: center;
    min-width: 0;
    text-align: end;
    gap: var(--space-3);
    font-size: var(--text-sm);
    color: var(--color-text-faint);
  }

  .stopped {
    color: var(--color-amber);
  }

  /* The dream under way, beside the atelier's name while another view is open. */
  .badge {
    padding: 0 var(--space-2);
    border-radius: var(--radius-full);
    background: var(--color-surface);
    font-size: var(--text-xs);
    font-variant-numeric: tabular-nums;
    color: var(--color-amber);
  }

  main {
    min-height: 0;
  }

  .problem {
    padding: var(--space-12);
    color: var(--color-text-muted);
  }
</style>

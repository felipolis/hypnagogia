<!--
  The user's dreams, newest first, each playing its forming while it is hovered; open one to
  watch it whole, see its recipe, or dream it again.
-->
<script lang="ts">
  import { convertFileSrc } from '@tauri-apps/api/core';

  import { formatOf, fromRecipe } from '$features/atelier/recipe';
  import type { Studio } from '$features/atelier/studio.svelte';
  import * as ipc from '$lib/ipc';

  import DreamDetail from './DreamDetail.svelte';
  import { dreamCount, dreamTitle } from './labels';

  interface Props {
    studio: Studio;
    /** Called after a saved dream was loaded into the atelier to dream again. */
    ondreamagain: () => void;
  }

  const { studio, ondreamagain }: Props = $props();

  let dreams: ipc.SavedDream[] | null = $state(null);
  let problem: string | null = $state(null);
  let opened: ipc.SavedDream | null = $state(null);

  // Lists the dreams on opening, and again whenever the atelier finishes one meanwhile.
  $effect(() => {
    const finished = studio.finished;
    ipc
      .listDreams()
      .then((saved) => {
        // A listing begun before a newer dream finished would leave that dream out.
        if (finished === studio.finished) {
          dreams = saved;
          problem = null;
        }
      })
      .catch((error: unknown) => {
        problem = String(error);
      });
  });

  /**
   * Moves the opened dream to the trash, and off the atelier's row if it was dreamed in this
   * session; the dialog says why when it cannot.
   */
  async function trash(saved: ipc.SavedDream): Promise<void> {
    dreams = await ipc.trashDream(saved.folder);
    studio.forget(saved.folder);
    opened = null;
  }

  function dreamAgain(saved: ipc.SavedDream): void {
    const { text, lab } = fromRecipe(saved.recipe.settings);
    studio.text = text;
    studio.lab = lab;
    studio.format = formatOf(saved.recipe);
    studio.labOpen = true;
    ondreamagain();
  }

  function play(event: PointerEvent | FocusEvent, playing: boolean): void {
    const video = (event.currentTarget as HTMLElement).querySelector('video');
    if (!video) {
      return;
    }
    if (playing) {
      video.currentTime = 0;
      video.play().catch((error: unknown) => {
        // Leaving the card before the video starts pauses it, which aborts play(): expected.
        if (error instanceof DOMException && error.name === 'AbortError') {
          return;
        }
        console.warn('Could not play the dream.', error);
      });
    } else {
      video.pause();
    }
  }
</script>

<section class="dreams">
  <header>
    <h1>My <em>dreams</em></h1>
    {#if dreams && dreams.length > 0}
      <p class="label">{dreamCount(dreams.length)}</p>
    {/if}
  </header>

  {#if problem}
    <p class="problem selectable" role="alert">{problem}</p>
  {:else if dreams === null}
    <p class="empty" role="status">Gathering your dreams…</p>
  {:else if dreams.length === 0}
    <p class="empty">Nothing dreamed yet. Your dreams will gather here, each with its recipe.</p>
  {:else}
    <ul>
      {#each dreams as saved (saved.id)}
        <li>
          <button
            type="button"
            class="card"
            onclick={() => (opened = saved)}
            onpointerenter={(event) => {
              play(event, true);
            }}
            onpointerleave={(event) => {
              play(event, false);
            }}
            onfocus={(event) => {
              play(event, true);
            }}
            onblur={(event) => {
              play(event, false);
            }}
          >
            <span class="frame" style:aspect-ratio="{saved.recipe.width} / {saved.recipe.height}">
              <img src={convertFileSrc(saved.image)} alt="" loading="lazy" />
              <video src={convertFileSrc(saved.video)} muted loop playsinline preload="none"
              ></video>
            </span>
            <span class="title">{dreamTitle(saved)}</span>
          </button>
        </li>
      {/each}
    </ul>
  {/if}
</section>

{#if opened}
  {@const shown = opened}
  <DreamDetail
    saved={shown}
    onclose={() => (opened = null)}
    ondreamagain={() => {
      dreamAgain(shown);
    }}
    ontrash={() => trash(shown)}
  />
{/if}

<style>
  .dreams {
    display: grid;
    align-content: start;
    gap: var(--space-10);
    height: 100%;
    padding: var(--space-12);
    overflow-y: auto;
  }

  header {
    display: grid;
    justify-items: center;
    gap: var(--space-2);
  }

  h1 {
    font-size: var(--text-3xl);
  }

  .empty,
  .problem {
    justify-self: center;
    max-width: var(--text-width);
    text-align: center;
    color: var(--color-text-muted);
  }

  ul {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(var(--column-card), 1fr));
    align-items: start;
    gap: var(--space-10) var(--space-6);
    padding: 0;
    list-style: none;
  }

  .card {
    display: grid;
    gap: var(--space-3);
    width: 100%;
    padding: 0;
    border: none;
    background: none;
    text-align: center;
    cursor: pointer;
  }

  .frame {
    position: relative;
    overflow: hidden;
    border-radius: var(--radius-md);
    background: var(--color-surface);
    box-shadow: var(--shadow-artwork);
  }

  .frame img,
  .frame video {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    transition: transform var(--duration-slow) var(--ease-drift);
  }

  .card:is(:hover, :focus-visible) .frame :is(img, video) {
    transform: scale(var(--scale-lift));
  }

  .title {
    font-family: var(--font-display);
    font-size: var(--text-lg);
    font-style: italic;
    line-height: var(--leading-snug);
    color: var(--color-text-muted);
  }
</style>

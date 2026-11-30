<!--
  The prompt, the way people typed them into Text2Art: a few words, a shape, and Dream.
-->
<script lang="ts">
  import { faFlask, faStop } from '@fortawesome/free-solid-svg-icons';

  import Icon from '$lib/ui/Icon.svelte';

  import { type Format, promptsOf } from './recipe';
  import type { Studio } from './studio.svelte';

  interface Props {
    studio: Studio;
  }

  const { studio }: Props = $props();

  const FORMATS: { id: Format; label: string }[] = [
    { id: 'widescreen', label: 'Widescreen' },
    { id: 'square', label: 'Square' },
    { id: 'portrait', label: 'Portrait' },
  ];

  const ready = $derived(
    studio.engine === 'ready' &&
      (promptsOf(studio.text).length > 0 || studio.lab?.initImage != null),
  );

  function submit(event: SubmitEvent): void {
    event.preventDefault();
    studio.dream().catch((error: unknown) => {
      console.error('Could not ask for the dream.', error);
    });
  }

  function cancel(): void {
    studio.cancel().catch((error: unknown) => {
      console.error('Could not cancel the dream.', error);
    });
  }
</script>

<form class="bar" onsubmit={submit}>
  <label class="visually-hidden" for="prompt">Prompt</label>
  <input
    id="prompt"
    class="prompt"
    type="text"
    autocomplete="off"
    spellcheck="false"
    placeholder="a lighthouse in a sea of clouds"
    bind:value={studio.text}
    disabled={studio.dreaming}
  />

  <fieldset class="formats" disabled={studio.dreaming}>
    <legend class="visually-hidden">Shape</legend>
    {#each FORMATS as format (format.id)}
      <label class:chosen={studio.format === format.id}>
        <input type="radio" name="format" value={format.id} bind:group={studio.format} />
        {format.label}
      </label>
    {/each}
  </fieldset>

  <button
    class="lab"
    type="button"
    aria-pressed={studio.labOpen}
    onclick={() => (studio.labOpen = !studio.labOpen)}
  >
    <Icon icon={faFlask} /> Lab
  </button>

  {#if studio.dreaming}
    <button
      class="button button-quiet"
      type="button"
      onclick={cancel}
      disabled={studio.current?.phase === 'cancelling'}
    >
      <Icon icon={faStop} /> Stop
    </button>
  {:else}
    <button class="button button-action" type="submit" disabled={!ready}>Dream</button>
  {/if}
</form>

<style>
  .bar {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    margin: 0 var(--space-8) var(--space-6);
    padding: var(--space-2) var(--space-2) var(--space-2) var(--space-6);
    border: var(--border-width) solid var(--color-line-strong);
    border-radius: var(--radius-full);
    background: var(--color-night-veil);
    backdrop-filter: blur(var(--blur-veil));
  }

  .prompt {
    flex: 1;
    min-width: 0;
    border: none;
    background: none;
    font-family: var(--font-display);
    font-size: var(--text-xl);
    font-style: italic;
    outline: none;
  }

  .prompt::placeholder {
    color: var(--color-text-faint);
  }

  .formats {
    display: flex;
    gap: var(--space-1);
    margin: 0;
    padding: 0;
    border: none;
  }

  .formats label,
  .lab {
    padding: var(--space-2) var(--space-3);
    border: none;
    border-radius: var(--radius-full);
    background: none;
    font-size: var(--text-sm);
    color: var(--color-text-faint);
    cursor: pointer;
    transition:
      color var(--duration-fast) ease,
      background-color var(--duration-fast) ease;
  }

  .formats input {
    position: absolute;
    opacity: 0;
    pointer-events: none;
  }

  .formats label:hover,
  .lab:hover {
    color: var(--color-text);
  }

  .formats label.chosen,
  .lab[aria-pressed='true'] {
    background: var(--color-surface);
    color: var(--color-text);
  }

  .formats label:has(:focus-visible) {
    outline: var(--focus-ring) solid var(--color-focus);
  }

  .lab {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
  }
</style>

<!--
  "Show in folder": opens the system's file manager on a dream's folder, and says so beside the
  button when it cannot.
-->
<script lang="ts">
  import { faFolderOpen } from '@fortawesome/free-solid-svg-icons';

  import * as ipc from '$lib/ipc';

  import Icon from './Icon.svelte';

  interface Props {
    folder: string;
    /** A link among words, or a button among buttons. */
    look: 'link' | 'button';
  }

  const { folder, look }: Props = $props();

  let failure: string | null = $state(null);

  function reveal(): void {
    failure = null;
    ipc.reveal(folder).catch((error: unknown) => {
      failure = `Could not show the folder: ${String(error)}`;
    });
  }
</script>

<button
  class={look === 'button' ? 'button button-quiet' : undefined}
  class:link={look === 'link'}
  type="button"
  onclick={reveal}
>
  <Icon icon={faFolderOpen} /> Show in folder
</button>
{#if failure !== null}
  <span class="failure selectable" role="alert">{failure}</span>
{/if}

<style>
  .link {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    padding: 0;
    border: none;
    background: none;
    color: var(--color-amber);
    cursor: pointer;
  }

  .failure {
    font-size: var(--text-sm);
    color: var(--color-amber);
  }
</style>

<!--
  The atelier: the dream forming on the stage, this session's dreams and their queue below
  it, the prompt under them, and the lab beside it when it is open.
-->
<script lang="ts">
  import LabPanel from './LabPanel.svelte';
  import PromptBar from './PromptBar.svelte';
  import Queue from './Queue.svelte';
  import Stage from './Stage.svelte';
  import type { Studio } from './studio.svelte';

  interface Props {
    studio: Studio;
  }

  const { studio }: Props = $props();
</script>

<div class="atelier" class:with-lab={studio.labOpen}>
  <div class="work">
    <Stage {studio} />
    <Queue {studio} />
    <PromptBar {studio} />
  </div>
  {#if studio.labOpen}
    <LabPanel {studio} />
  {/if}
</div>

<style>
  .atelier {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    height: 100%;
  }

  .with-lab {
    grid-template-columns: minmax(0, 1fr) var(--column-room);
  }

  .work {
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto auto;
    min-height: 0;
  }
</style>

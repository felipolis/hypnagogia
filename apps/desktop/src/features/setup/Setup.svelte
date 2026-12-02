<!--
  The first run: the Atelier installs its dream engine, explaining what it fetches and why,
  and showing how far it has come.
-->
<script lang="ts">
  import { faDownload, faFileLines, faRotateRight } from '@fortawesome/free-solid-svg-icons';
  import { onMount } from 'svelte';

  import { percent } from '$lib/format';
  import * as ipc from '$lib/ipc';
  import Icon from '$lib/ui/Icon.svelte';

  interface Props {
    /** Called once the engine is installed. */
    onready: () => void;
  }

  const { onready }: Props = $props();

  type Stage = 'intro' | 'uv' | 'engine' | 'failed';

  const FETCHING_UV = 'Fetching uv, the installer';
  const INSTALLING = 'Installing Python, PyTorch and the engine';

  let stage = $state<Stage>('intro');
  let uvProgress: string | null = $state(null);
  let lastLine = $state('');
  let failure = $state('');
  /** Why the logs could not be shown, apart from why the installation failed. */
  let logsFailure: string | null = $state(null);

  onMount(() => {
    let stop: (() => void) | undefined;
    ipc
      .onInstall((progress) => {
        switch (progress.stage) {
          case 'uv':
            stage = 'uv';
            uvProgress =
              progress.totalBytes === null
                ? null
                : percent(progress.doneBytes, progress.totalBytes);
            break;
          case 'engine':
            stage = 'engine';
            lastLine = progress.line;
            break;
          case 'ready':
            onready();
            break;
          case 'failed':
            stage = 'failed';
            failure = progress.message;
            break;
        }
      })
      .then((unlisten) => {
        stop = unlisten;
      })
      .catch((error: unknown) => {
        stage = 'failed';
        failure = String(error);
      });
    return () => stop?.();
  });

  /** What screen readers hear: each step as it begins, not uv's every line or percent. */
  const announcement = $derived(
    stage === 'uv' ? FETCHING_UV : stage === 'engine' ? INSTALLING : '',
  );

  function prepare(): void {
    logsFailure = null;
    stage = 'uv';
    ipc.installEngine().catch((error: unknown) => {
      stage = 'failed';
      failure = String(error);
    });
  }

  function showLogs(): void {
    logsFailure = null;
    ipc.revealLogs().catch((error: unknown) => {
      logsFailure = `Could not show the logs: ${String(error)}`;
    });
  }
</script>

<section class="setup">
  <h1>Preparing your <em>atelier</em></h1>
  <p class="lead">
    The first time it opens, the Atelier installs its dream engine: Python, PyTorch and VQGAN+CLIP,
    about 3 GB to download, once. The models follow later, each the first time a dream needs it.
  </p>

  <p class="visually-hidden" aria-live="polite">{announcement}</p>

  {#if stage === 'intro'}
    <button class="button button-action" type="button" onclick={prepare}>
      <Icon icon={faDownload} /> Prepare the atelier
    </button>
  {:else if stage === 'failed'}
    <p class="failure selectable" role="alert">{failure}</p>
    <div class="actions">
      <button class="button button-action" type="button" onclick={prepare}>
        <Icon icon={faRotateRight} /> Try again
      </button>
      <button class="button button-quiet" type="button" onclick={showLogs}>
        <Icon icon={faFileLines} /> Show the logs
      </button>
    </div>
    {#if logsFailure !== null}
      <p class="failure selectable" role="alert">{logsFailure}</p>
    {/if}
  {:else}
    <ol class="steps">
      <li class:done={stage === 'engine'}>
        <span class="name">{FETCHING_UV}</span>
        <span class="state">{stage === 'engine' ? 'Done' : (uvProgress ?? 'Starting')}</span>
      </li>
      <li class:waiting={stage === 'uv'}>
        <span class="name">{INSTALLING}</span>
        {#if stage === 'engine'}
          <span class="flow" aria-hidden="true"></span>
          <span class="line selectable">{lastLine}</span>
        {/if}
      </li>
    </ol>
    <p class="note">This takes a while. You can leave it running; nothing here needs you.</p>
  {/if}
</section>

<style>
  .setup {
    display: grid;
    justify-items: center;
    align-content: center;
    gap: var(--space-8);
    height: 100%;
    padding: var(--space-12);
    text-align: center;
  }

  h1 {
    font-size: var(--text-3xl);
  }

  .lead {
    max-width: var(--text-width);
    font-size: var(--text-lg);
    color: var(--color-text-muted);
  }

  .actions {
    display: flex;
    gap: var(--space-4);
  }

  /* uv's reason can span several lines, its "Caused by:" ones included. */
  .failure {
    max-width: var(--text-width);
    color: var(--color-amber);
    white-space: pre-wrap;
  }

  .steps {
    display: grid;
    gap: var(--space-6);
    width: min(100%, var(--text-width));
    padding: 0;
    list-style: none;
    text-align: left;
  }

  .steps li {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: var(--space-2) var(--space-4);
  }

  .waiting {
    opacity: var(--opacity-disabled);
  }

  .state {
    color: var(--color-text-faint);
    font-variant-numeric: tabular-nums;
  }

  .done .state {
    color: var(--color-amber);
  }

  /* No size is known for uv's downloads, so the bar only shows that work goes on. */
  .flow {
    /* How much of the bar the moving light covers. */
    --sweep: 40%;
    grid-column: 1 / -1;
    height: var(--space-px);
    border-radius: var(--radius-full);
    background: linear-gradient(to right, transparent, var(--color-amber), transparent) 0 0 /
      var(--sweep) 100% no-repeat var(--color-line);
    animation: setup-flow var(--duration-dawn) ease-in-out infinite;
  }

  @keyframes setup-flow {
    from {
      background-position: calc(-1 * var(--sweep)) 0;
    }

    to {
      background-position: calc(100% + var(--sweep)) 0;
    }
  }

  .line {
    grid-column: 1 / -1;
    overflow: hidden;
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    white-space: nowrap;
    text-overflow: ellipsis;
    color: var(--color-text-faint);
  }

  .note {
    font-size: var(--text-sm);
    color: var(--color-text-faint);
  }
</style>

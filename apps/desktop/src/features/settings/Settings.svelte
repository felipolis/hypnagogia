<!--
  Where dreams are saved, the downloaded models, the logs, updates, and where the Atelier
  comes from.
-->
<script lang="ts">
  import {
    faArrowsRotate,
    faCircleInfo,
    faCode,
    faDownload,
    faFileLines,
    faFolderOpen,
    faGlobe,
    faHardDrive,
    faHouse,
    faRotateLeft,
    faTrashCan,
    faTriangleExclamation,
  } from '@fortawesome/free-solid-svg-icons';
  import { getVersion } from '@tauri-apps/api/app';
  import { onMount } from 'svelte';

  import { fileSize } from '$lib/format';
  import * as ipc from '$lib/ipc';
  import Icon from '$lib/ui/Icon.svelte';

  import { modelsOnDisk, totalBytes } from './models';

  interface Props {
    /** Whether a dream is being dreamed or waits: its models must stay until it ends. */
    dreaming: boolean;
  }

  const { dreaming }: Props = $props();

  /** The row of leftovers, which go all together. */
  const LEFTOVERS = 'leftovers';

  let models: ipc.DownloadedModel[] | null = $state(null);
  const onDisk = $derived(models === null ? null : modelsOnDisk(models));
  /** The row whose Remove was pressed, asking to be confirmed. */
  let confirming: string | null = $state(null);
  /** The row being removed, until it is gone. */
  let removing: string | null = $state(null);
  const keyOf = (model: ipc.DownloadedModel): string => `${model.kind}/${model.name}`;

  /** Removes these entries one after another, as one row of the list. */
  async function removeAll(row: string, entries: readonly ipc.DownloadedModel[]): Promise<void> {
    confirming = null;
    removing = row;
    problems.models = null;
    try {
      for (const entry of entries) {
        models = await ipc.removeModel(entry.kind, entry.name);
      }
    } catch (error: unknown) {
      report('models')(error);
    } finally {
      removing = null;
    }
  }

  let settings: ipc.Settings | null = $state(null);
  let version = $state('');
  let update: ipc.AvailableUpdate | null = $state(null);
  let checked = $state(false);
  let checking = $state(false);
  let installing = $state(false);
  /** The parts of the view, each saying under its heading what went wrong in it. */
  type Part = 'folder' | 'models' | 'logs' | 'updates' | 'links';

  /** What went wrong in each part, until it is tried again. */
  const problems: Record<Part, string | null> = $state({
    folder: null,
    models: null,
    logs: null,
    updates: null,
    links: null,
  });

  const report =
    (part: Part) =>
    (error: unknown): void => {
      problems[part] = String(error);
    };

  onMount(() => {
    ipc
      .getSettings()
      .then((loaded) => {
        settings = loaded;
      })
      .catch(report('folder'));
    getVersion()
      .then((current) => {
        version = current;
      })
      .catch(report('updates'));
    ipc
      .listModels()
      .then((listed) => {
        models = listed;
      })
      .catch(report('models'));
  });

  async function chooseFolder(): Promise<void> {
    problems.folder = null;
    const chosen = await ipc.chooseDreamsFolder();
    if (chosen !== null) {
      settings = chosen;
    }
  }

  function useDefaultFolder(): void {
    problems.folder = null;
    ipc
      .useDefaultDreamsFolder()
      .then((saved) => {
        settings = saved;
      })
      .catch(report('folder'));
  }

  function showLogs(): void {
    problems.logs = null;
    ipc.revealLogs().catch(report('logs'));
  }

  function openLink(link: ipc.Link): void {
    problems.links = null;
    ipc.openLink(link).catch(report('links'));
  }

  function check(): void {
    problems.updates = null;
    checking = true;
    ipc
      .checkForUpdate()
      .then((found) => {
        update = found;
        checked = true;
      })
      .catch(report('updates'))
      .finally(() => {
        checking = false;
      });
  }

  function install(): void {
    problems.updates = null;
    installing = true;
    // A successful install restarts the Atelier; any other outcome lets the user try again.
    ipc
      .installUpdate()
      .catch(report('updates'))
      .finally(() => {
        installing = false;
      });
  }
</script>

{#snippet problem(part: Part)}
  {#if problems[part] !== null}
    <p class="problem selectable" role="alert">{problems[part]}</p>
  {/if}
{/snippet}

{#snippet row(key: string, label: string, bytes: number, entries: ipc.DownloadedModel[])}
  <li>
    <span class="selectable">{label}</span>
    <span class="size">{fileSize(bytes)}</span>
    {#if confirming === key}
      <span class="confirm">
        <button
          class="button button-action"
          type="button"
          disabled={dreaming}
          onclick={() => {
            void removeAll(key, entries);
          }}
        >
          <Icon icon={faTrashCan} /> Remove it
        </button>
        <button class="button button-quiet" type="button" onclick={() => (confirming = null)}>
          Keep it
        </button>
      </span>
    {:else}
      <button
        class="button button-quiet"
        type="button"
        disabled={dreaming || removing !== null}
        onclick={() => (confirming = key)}
      >
        <Icon icon={faTrashCan} />
        {removing === key ? 'Removing…' : 'Remove…'}
      </button>
    {/if}
  </li>
{/snippet}

<div class="scroll">
  <section class="settings">
    <h1><em>Settings</em></h1>

    <section>
      <h2><Icon icon={faFolderOpen} /> Where dreams are saved</h2>
      {#if settings?.unreadable}
        <p class="problem selectable" role="alert">
          Your settings could not be read, so the Atelier is using the defaults until you save new
          ones: {settings.unreadable}
        </p>
        <div class="actions">
          <button class="button button-quiet" type="button" onclick={useDefaultFolder}>
            <Icon icon={faRotateLeft} /> Reset the settings
          </button>
        </div>
      {/if}
      {#if settings}
        <p class="path selectable">{settings.dreamsFolder}</p>
        <p class="hint">
          New dreams are saved here. Dreams saved before stay where they are, and My dreams shows
          the ones in this folder.
        </p>
        <div class="actions">
          <button
            class="button button-quiet"
            type="button"
            onclick={() => {
              chooseFolder().catch(report('folder'));
            }}
          >
            <Icon icon={faFolderOpen} /> Choose another folder…
          </button>
          {#if !settings.defaultDreamsFolder}
            <button class="button button-quiet" type="button" onclick={useDefaultFolder}>
              <Icon icon={faHouse} /> Use the default folder
            </button>
          {/if}
        </div>
      {/if}
      {@render problem('folder')}
    </section>

    <section>
      <h2><Icon icon={faHardDrive} /> Downloaded models</h2>
      {#if models && onDisk}
        <p>
          A model is downloaded the first time a dream needs it, and kept: these take {fileSize(
            totalBytes(models),
          )}. Remove one to free its space; it is downloaded again when a dream needs it.
        </p>
        {#if dreaming}
          <p class="hint">Models can be removed once no dream is forming or waiting its turn.</p>
        {/if}
        {#if models.length > 0}
          <ul class="models">
            {#each onDisk.named as { model, label } (keyOf(model))}
              {@render row(keyOf(model), label, model.bytes, [model])}
            {/each}
            {#if onDisk.leftovers.length > 0}
              {@render row(
                LEFTOVERS,
                'Earlier downloads and leftovers',
                totalBytes(onDisk.leftovers),
                onDisk.leftovers,
              )}
            {/if}
          </ul>
        {:else}
          <p>No model is downloaded yet.</p>
        {/if}
      {/if}
      {@render problem('models')}
    </section>

    <section>
      <h2><Icon icon={faTriangleExclamation} /> When something goes wrong</h2>
      <p>
        The Atelier and its engine keep logs of what they did, which help to find out why something
        failed.
      </p>
      <div class="actions">
        <button class="button button-quiet" type="button" onclick={showLogs}>
          <Icon icon={faFileLines} /> Show the logs
        </button>
      </div>
      {@render problem('logs')}
    </section>

    <section>
      <h2><Icon icon={faArrowsRotate} /> Updates</h2>
      <p>This is version {version}.</p>
      {#if update}
        <p>Version {update.version} is out.</p>
        {#if dreaming}
          <p class="hint">
            Installing restarts the Atelier, so it waits until no dream is forming or waiting its
            turn.
          </p>
        {/if}
        <div class="actions">
          <button
            class="button button-action"
            type="button"
            onclick={install}
            disabled={installing || dreaming}
          >
            <Icon icon={faDownload} />
            {installing ? 'Installing…' : 'Install and restart'}
          </button>
        </div>
      {:else}
        {#if checked}
          <p>It is the latest.</p>
        {/if}
        <div class="actions">
          <button class="button button-quiet" type="button" onclick={check} disabled={checking}>
            <Icon icon={faArrowsRotate} />
            {checking ? 'Looking…' : 'Look for a new version'}
          </button>
        </div>
      {/if}
      {@render problem('updates')}
    </section>

    <section>
      <h2><Icon icon={faCircleInfo} /> About</h2>
      <p>
        Hypnagogia keeps 2021's VQGAN+CLIP dreaming, made in memory of Text2Art. The dream loop is
        Katherine Crowson's; VQGAN is by Esser, Rombach and Ommer; CLIP is by OpenAI.
      </p>
      <div class="actions">
        <button
          class="button button-quiet"
          type="button"
          onclick={() => {
            openLink('website');
          }}
        >
          <Icon icon={faGlobe} /> The gallery and how it works
        </button>
        <button
          class="button button-quiet"
          type="button"
          onclick={() => {
            openLink('repository');
          }}
        >
          <Icon icon={faCode} /> Source code on GitHub
        </button>
      </div>
      {@render problem('links')}
    </section>
  </section>
</div>

<style>
  /* The whole view scrolls, so the scroll bar sits at the window's edge. */
  .scroll {
    height: 100%;
    overflow-y: auto;
  }

  .settings {
    display: grid;
    align-content: start;
    gap: var(--space-10);
    width: min(100%, var(--text-width) + 2 * var(--space-12));
    margin-inline: auto;
    padding: var(--space-12);
  }

  h1 {
    font-size: var(--text-3xl);
    text-align: center;
  }

  section section {
    display: grid;
    gap: var(--space-3);
  }

  h2 {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    font-size: var(--text-xl);
  }

  /* The heading's icon, in the colour the Atelier marks its own things with. */
  h2 :global(.icon) {
    color: var(--color-amber);
  }

  p {
    color: var(--color-text-muted);
  }

  .path {
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    overflow-wrap: anywhere;
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
  }

  .problem {
    color: var(--color-amber);
  }

  .hint {
    font-size: var(--text-sm);
    color: var(--color-text-faint);
  }

  .models {
    display: grid;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .models li {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    gap: var(--space-4);
    align-items: center;
    padding-block: var(--space-2);
    border-bottom: var(--border-width) solid var(--color-line);
  }

  .size {
    font-variant-numeric: tabular-nums;
    color: var(--color-text-muted);
  }

  .confirm {
    display: flex;
    gap: var(--space-2);
  }
</style>

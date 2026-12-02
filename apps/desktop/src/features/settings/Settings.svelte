<!--
  Where dreams are saved, the engine's logs, updates, and where the Atelier comes from.
-->
<script lang="ts">
  import { getVersion } from '@tauri-apps/api/app';
  import { onMount } from 'svelte';

  import * as ipc from '$lib/ipc';

  let settings: ipc.Settings | null = $state(null);
  let version = $state('');
  let update: ipc.AvailableUpdate | null = $state(null);
  let checked = $state(false);
  let checking = $state(false);
  let installing = $state(false);
  let problem: string | null = $state(null);

  const report = (error: unknown): void => {
    problem = String(error);
  };

  onMount(() => {
    ipc
      .getSettings()
      .then((loaded) => {
        settings = loaded;
      })
      .catch(report);
    getVersion()
      .then((current) => {
        version = current;
      })
      .catch(report);
  });

  async function chooseFolder(): Promise<void> {
    const chosen = await ipc.chooseDreamsFolder();
    if (chosen !== null) {
      settings = chosen;
    }
  }

  function useDefaultFolder(): void {
    ipc
      .useDefaultDreamsFolder()
      .then((saved) => {
        settings = saved;
      })
      .catch(report);
  }

  function check(): void {
    checking = true;
    ipc
      .checkForUpdate()
      .then((found) => {
        update = found;
        checked = true;
      })
      .catch(report)
      .finally(() => {
        checking = false;
      });
  }

  function install(): void {
    installing = true;
    // A successful install restarts the Atelier; any other outcome lets the user try again.
    ipc
      .installUpdate()
      .catch(report)
      .finally(() => {
        installing = false;
      });
  }
</script>

<div class="scroll">
  <section class="settings">
    <h1><em>Settings</em></h1>

    {#if problem}
      <p class="problem selectable" role="alert">{problem}</p>
    {/if}

    <section>
      <h2>Where dreams are saved</h2>
      {#if settings?.unreadable}
        <p class="problem selectable" role="alert">
          Your settings could not be read, so the Atelier is using the defaults until you save new
          ones: {settings.unreadable}
        </p>
        <div class="actions">
          <button class="button button-quiet" type="button" onclick={useDefaultFolder}>
            Reset the settings
          </button>
        </div>
      {/if}
      {#if settings}
        <p class="path selectable">{settings.dreamsFolder}</p>
        <div class="actions">
          <button
            class="button button-quiet"
            type="button"
            onclick={() => {
              chooseFolder().catch(report);
            }}
          >
            Choose another folder…
          </button>
          {#if !settings.defaultDreamsFolder}
            <button class="button button-quiet" type="button" onclick={useDefaultFolder}>
              Use the default folder
            </button>
          {/if}
        </div>
      {/if}
    </section>

    <section>
      <h2>When something goes wrong</h2>
      <p>
        The Atelier and its engine keep logs of what they did, which help to find out why something
        failed.
      </p>
      <div class="actions">
        <button
          class="button button-quiet"
          type="button"
          onclick={() => {
            ipc.revealLogs().catch(report);
          }}
        >
          Show the logs
        </button>
      </div>
    </section>

    <section>
      <h2>Updates</h2>
      <p>This is version {version}.</p>
      {#if update}
        <p>Version {update.version} is out.</p>
        <div class="actions">
          <button
            class="button button-action"
            type="button"
            onclick={install}
            disabled={installing}
          >
            {installing ? 'Installing…' : 'Install and restart'}
          </button>
        </div>
      {:else}
        {#if checked}
          <p>It is the latest.</p>
        {/if}
        <div class="actions">
          <button class="button button-quiet" type="button" onclick={check} disabled={checking}>
            {checking ? 'Looking…' : 'Look for a new version'}
          </button>
        </div>
      {/if}
    </section>

    <section>
      <h2>About</h2>
      <p>
        Hypnagogia keeps 2021's VQGAN+CLIP dreaming, made in memory of Text2Art. The dream loop is
        Katherine Crowson's; VQGAN is by Esser, Rombach and Ommer; CLIP is by OpenAI.
      </p>
      <div class="actions">
        <button
          class="button button-quiet"
          type="button"
          onclick={() => {
            ipc.openLink('website').catch(report);
          }}
        >
          The gallery and how it works
        </button>
        <button
          class="button button-quiet"
          type="button"
          onclick={() => {
            ipc.openLink('repository').catch(report);
          }}
        >
          Source code on GitHub
        </button>
      </div>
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
    font-size: var(--text-xl);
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
</style>

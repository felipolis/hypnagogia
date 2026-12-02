<!--
  The prompt, the way people typed them into Text2Art: a few words, a shape, a quality, and Dream.
-->
<script lang="ts">
  import { faFlask, faMoon, faRotateRight } from '@fortawesome/free-solid-svg-icons';
  import { tick } from 'svelte';

  import Icon from '$lib/ui/Icon.svelte';

  import { QUALITIES, type Quality } from '$lib/engine';
  import { gigabytesNeeded } from '$lib/format';

  import { focusById, LAB_TOGGLE_ID, labFieldId, PROMPT_ID } from './focus';
  import { fits, type Format, qualityOf, withQuality } from './recipe';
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

  const QUALITY_LABELS: Record<Quality, string> = {
    sketch: 'Sketch',
    normal: 'Normal',
    fine: 'Fine',
  };

  /**
   * Each quality on offer, with the memory it needs when this graphics card lacks it. The names
   * show at once; what each stands for comes with the engine's guide as it wakes.
   */
  const qualities = $derived(
    QUALITIES.map((id) => {
      const preset = studio.guide?.qualities[id];
      const need =
        preset === undefined || fits(preset, studio.device)
          ? null
          : gigabytesNeeded(preset.memoryBytes);
      return { id, need };
    }),
  );
  /** The qualities and the lab wait for the engine's guide, which says what they can hold. */
  const waitingForGuide = $derived(studio.guide === null);
  const quality = $derived(studio.guide && studio.lab ? qualityOf(studio.lab, studio.guide) : null);

  function chooseQuality(chosen: Quality): void {
    if (studio.guide && studio.lab) {
      studio.lab = withQuality(studio.lab, studio.guide.qualities[chosen]);
    }
  }

  /**
   * Why Dream cannot be pressed, said under the bar so it is never disabled silently. An empty
   * prompt needs no words: the empty field says it.
   */
  const blocked = $derived.by(() => {
    if (studio.engine === 'waking') {
      return 'Dream is ready once the engine wakes.';
    }
    if (studio.engine === 'stopped') {
      return studio.startFailure === null
        ? 'The engine stopped. Restart it to dream again.'
        : `The engine could not start: ${studio.startFailure}`;
    }
    return studio.request?.ok === false ? studio.request.problem : null;
  });
  /** The lab field to fix, when that is why Dream cannot be pressed. */
  const field = $derived(
    studio.engine === 'ready' && studio.request?.ok === false ? studio.request.field : null,
  );

  /** Opens the lab on the field it refuses. */
  async function fix(): Promise<void> {
    if (field === null) {
      return;
    }
    studio.labOpen = true;
    await tick();
    focusById(labFieldId(field));
  }

  // The studio shows on the stage whatever goes wrong when it asks, so neither call rejects.
  function submit(event: SubmitEvent): void {
    event.preventDefault();
    void studio.dream();
  }

  /** While a dream is under way, Dream asks for the next one. */
  const underWay = $derived(studio.underWay);
</script>

<div class="dock">
  <form class="bar" onsubmit={submit}>
    <label class="visually-hidden" for="prompt">Prompt</label>
    <input
      id={PROMPT_ID}
      class="prompt"
      type="text"
      autocomplete="off"
      spellcheck="false"
      placeholder="a lighthouse in a sea of clouds"
      bind:value={studio.text}
    />

    <fieldset class="choices">
      <legend class="visually-hidden">Shape</legend>
      {#each FORMATS as format (format.id)}
        <label class:chosen={studio.format === format.id}>
          <input type="radio" name="format" value={format.id} bind:group={studio.format} />
          {format.label}
        </label>
      {/each}
    </fieldset>

    <fieldset class="choices" disabled={waitingForGuide}>
      <legend class="visually-hidden">Quality</legend>
      {#each qualities as option (option.id)}
        <label
          class:chosen={quality === option.id}
          title={option.need === null
            ? undefined
            : `Needs a graphics card with ${option.need} of memory or more`}
        >
          <input
            type="radio"
            name="quality"
            value={option.id}
            checked={quality === option.id}
            onchange={() => {
              chooseQuality(option.id);
            }}
          />
          {QUALITY_LABELS[option.id]}
          {#if option.need !== null}
            <span class="need">{option.need}</span>
          {/if}
        </label>
      {/each}
    </fieldset>

    <button
      id={LAB_TOGGLE_ID}
      class="lab"
      type="button"
      aria-pressed={studio.labOpen}
      disabled={waitingForGuide}
      onclick={() => (studio.labOpen = !studio.labOpen)}
    >
      <Icon icon={faFlask} /> Lab
    </button>

    <!-- While a dream is under way, another waits its turn behind it. -->
    <button
      class="button button-action"
      type="submit"
      disabled={!studio.canDream}
      aria-describedby={blocked === null ? undefined : 'dream-blocked'}
    >
      <Icon icon={faMoon} />
      {underWay ? 'Dream next' : 'Dream'}
    </button>
  </form>
  <div class="blocked">
    <!-- Always there, so screen readers hear a reason as it appears. -->
    <p id="dream-blocked" class="selectable" role="status">{blocked ?? ''}</p>
    {#if studio.engine === 'stopped'}
      <button class="link" type="button" onclick={() => void studio.restart()}>
        <Icon icon={faRotateRight} /> Restart the engine
      </button>
    {:else if field !== null}
      <button class="link" type="button" onclick={() => void fix()}>
        <Icon icon={faFlask} /> Fix it in the lab
      </button>
    {/if}
  </div>
</div>

<style>
  /* The bar lays itself out by its own width, which the lab beside it takes from. */
  .dock {
    container-type: inline-size;
    margin: 0 var(--space-8) var(--space-6);
  }

  .bar {
    display: flex;
    align-items: center;
    gap: var(--space-3);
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

  .choices {
    display: flex;
    gap: var(--space-1);
    margin: 0;
    padding: 0;
    border: none;
  }

  .choices + .choices {
    padding-left: var(--space-3);
    border-left: var(--border-width) solid var(--color-line);
  }

  .choices label,
  .lab {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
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

  .choices input {
    position: absolute;
    opacity: 0;
    pointer-events: none;
  }

  .choices:not(:disabled) label:hover,
  .lab:enabled:hover {
    color: var(--color-text);
  }

  .choices:disabled label,
  .lab:disabled {
    opacity: var(--opacity-disabled);
    cursor: default;
  }

  .choices label.chosen,
  .lab[aria-pressed='true'] {
    background: var(--color-surface);
    color: var(--color-text);
  }

  /* What a quality needs, beside its name, where this graphics card has less. */
  .need {
    margin-left: var(--space-1);
    font-size: var(--text-xs);
    color: var(--color-text-faint);
  }

  .choices label:has(:focus-visible) {
    outline: var(--focus-ring) solid var(--color-focus);
  }

  .blocked {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-4);
    padding: 0 var(--space-6);
    font-size: var(--text-sm);
    color: var(--color-amber);
  }

  .blocked:has(:not(:empty)) {
    padding-top: var(--space-2);
  }

  .link {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    padding: 0;
    border: none;
    background: none;
    color: var(--color-amber);
    text-decoration: underline;
    cursor: pointer;
  }

  /*
   * Where the choices would leave the prompt too little room (about 22 rem, a short prompt),
   * the prompt takes a line of its own above them.
   */
  @container (width < 68rem) {
    .bar {
      flex-wrap: wrap;
      border-radius: var(--radius-lg);
    }

    .prompt {
      flex-basis: 100%;
      padding-block: var(--space-2);
    }

    .lab {
      margin-left: auto;
    }
  }

  /* Narrower still, shape and quality take a line each, and need no line between them. */
  @container (width < 48rem) {
    .choices + .choices {
      padding-left: 0;
      border-left: none;
    }
  }
</style>

<!--
  A Font Awesome icon, drawn as inline SVG: no font, no stylesheet. It takes the colour of the
  text around it.
-->
<script lang="ts">
  import type { IconDefinition } from '@fortawesome/fontawesome-common-types';

  interface Props {
    icon: IconDefinition;
    /** Read by screen readers; leave it out when text beside it says the same. */
    label?: string;
  }

  const { icon, label }: Props = $props();
  const [width, height, , , path] = $derived(icon.icon);
  const paths = $derived(Array.isArray(path) ? path : [path]);
</script>

<svg
  class="icon"
  viewBox="0 0 {width} {height}"
  role={label ? 'img' : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : 'true'}
  focusable="false"
>
  {#each paths as d (d)}
    <path {d} fill="currentColor" />
  {/each}
</svg>

<style>
  .icon {
    flex: none;
    width: var(--size-icon);
    height: var(--size-icon);
  }
</style>

/** Whether the visitor asked their system for less motion; scripts then keep things still. */
export function prefersStillness(): boolean {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

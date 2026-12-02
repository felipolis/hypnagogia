/**
 * Where the focus goes once the control that had it is gone or done: the atelier's parts lead
 * the user back to the prompt, the lab's toggle or the field to fix, by these ids.
 */
import type { LabField } from './recipe';

export const PROMPT_ID = 'prompt';
export const LAB_TOGGLE_ID = 'lab-toggle';

/** The id of a lab field's input, and of the problem said under it. */
export const labFieldId = (field: LabField): string => `lab-${field}`;
export const labProblemId = (field: LabField): string => `lab-${field}-problem`;

export function focusById(id: string): void {
  document.getElementById(id)?.focus();
}

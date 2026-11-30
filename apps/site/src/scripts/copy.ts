/** Copies a work's command line to the clipboard and says so on the button for a moment. */

const CONFIRMATION_MS = 1600;

export function copyCommands(): void {
  for (const button of document.querySelectorAll<HTMLButtonElement>('[data-copy-command]')) {
    const command = button.parentElement?.querySelector('[data-command]')?.textContent;
    const label = button.querySelector('[data-copy-label]');
    if (!command || !label) {
      continue;
    }
    const idle = label.textContent;
    button.addEventListener('click', () => {
      navigator.clipboard
        .writeText(command)
        .then(() => {
          label.textContent = 'Copied';
          window.setTimeout(() => {
            label.textContent = idle;
          }, CONFIRMATION_MS);
        })
        .catch((error: unknown) => {
          label.textContent = 'Select and copy it';
          console.warn('Could not copy the command.', error);
        });
    });
  }
}

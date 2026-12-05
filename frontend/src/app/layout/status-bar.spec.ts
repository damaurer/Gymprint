import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../testing/a11y';
import { provideTestTranslations } from '../../testing/translations';
import { StatusBar } from './status-bar';

describe('StatusBar', () => {
  it('stays empty but present as a live region when nothing is pending', async () => {
    await render(StatusBar, { providers: [provideTestTranslations()] });
    expect(screen.getByRole('status').textContent?.trim()).toBe('');
  });

  it('announces offline state, pending changes and conflicts', async () => {
    const details = vi.fn();
    const { container } = await render(StatusBar, {
      inputs: { offline: true, pending: 3, conflicts: 1 },
      on: { details },
      providers: [provideTestTranslations()],
    });
    const status = screen.getByRole('status');
    expect(status.textContent).toContain('Offline – alles außer KI verfügbar');
    expect(status.textContent).toContain('3 Änderungen nicht übertragen');
    expect(status.textContent).toContain('1 Konflikt');
    fireEvent.click(screen.getByRole('button', { name: /Offline/ }));
    expect(details).toHaveBeenCalledTimes(1);
    await expectNoA11yViolations(container);
  });

  it('offers a reload when an update is available', async () => {
    const update = vi.fn();
    const { container } = await render(StatusBar, {
      inputs: { updateAvailable: true },
      on: { update },
      providers: [provideTestTranslations()],
    });
    // Ohne Offline, Änderungen oder Konflikte gibt es keinen leeren Detail-Knopf
    expect(screen.getAllByRole('button').length).toBe(1);
    fireEvent.click(screen.getByRole('button', { name: 'Neu laden' }));
    expect(update).toHaveBeenCalledTimes(1);
    await expectNoA11yViolations(container);
  });

  it('asks to sign in again when the session expired', async () => {
    const signIn = vi.fn();
    const { container } = await render(StatusBar, {
      inputs: { signedOut: true },
      on: { signIn },
      providers: [provideTestTranslations()],
    });
    expect(screen.getByRole('status').textContent).toContain('deine Daten bleiben auf dem Gerät');
    fireEvent.click(screen.getByRole('button', { name: 'Erneut anmelden' }));
    expect(signIn).toHaveBeenCalledTimes(1);
    await expectNoA11yViolations(container);
  });
});

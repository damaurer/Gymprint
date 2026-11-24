import { fireEvent, render, screen } from '@testing-library/angular';
import { TestBed } from '@angular/core/testing';
import { ChangeDetectionStrategy, Component } from '@angular/core';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { ConfirmOptions, ConfirmService } from './confirm';

@Component({ template: '', changeDetection: ChangeDetectionStrategy.OnPush })
class Host {}

describe('ConfirmService', () => {
  beforeEach(() => {
    vi.stubGlobal('matchMedia', () => ({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  async function open(options: Partial<ConfirmOptions> = {}) {
    await render(Host, { providers: [provideTestTranslations()] });
    const answer = TestBed.inject(ConfirmService).confirm({
      title: 'Training beenden?',
      message: 'Noch offen: 2 Übungen.',
      confirmLabel: 'Speichern',
      ...options,
    });
    const dialog = await screen.findByRole('dialog', {
      name: options.title ?? 'Training beenden?',
    });
    return { answer, dialog };
  }

  it('resolves true on confirm', async () => {
    const { answer, dialog } = await open();
    await expectNoA11yViolations(dialog);
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await expect(answer).resolves.toBe(true);
  });

  it('resolves false on cancel', async () => {
    const { answer } = await open();
    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    await expect(answer).resolves.toBe(false);
  });

  it('asks for the word before a destructive action', async () => {
    const { answer, dialog } = await open({
      title: 'Konto löschen',
      confirmLabel: 'Endgültig löschen',
      danger: true,
      requireText: 'LÖSCHEN',
    });
    const confirm = screen.getByRole('button', { name: 'Endgültig löschen' }) as HTMLButtonElement;
    expect(confirm.disabled).toBe(true);
    const input = screen.getByRole('textbox', { name: 'Zum Bestätigen „LÖSCHEN“ eingeben' });
    fireEvent.input(input, { target: { value: 'lösch' } });
    expect(confirm.disabled).toBe(true);
    fireEvent.input(input, { target: { value: 'löschen ' } });
    await screen.findByRole('button', { name: 'Endgültig löschen' });
    expect(confirm.disabled).toBe(false);
    await expectNoA11yViolations(dialog);
    fireEvent.click(confirm);
    await expect(answer).resolves.toBe(true);
  });
});

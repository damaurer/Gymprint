import { signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import type { PairingView } from './connect-flow';
import { RivalPairingSheet } from './pairing-sheet';
import { SHEET_DATA } from '../../shared/ui/sheet/sheet-ref';

describe('RivalPairingSheet', () => {
  async function setup(view: Partial<PairingView>) {
    const flow = {
      pairing: signal<PairingView>({
        pairingId: 'p1',
        name: 'Sam Becker',
        via: 'qr',
        phase: 'confirm',
        error: null,
        deadlineAt: 0,
        busy: false,
        ...view,
      }),
      pairingRemaining: signal(108_000),
      confirm: vi.fn(),
      cancel: vi.fn(),
      retry: vi.fn(),
      finish: vi.fn(),
    };
    const rendered = await render(RivalPairingSheet, {
      providers: [provideTestTranslations(), { provide: SHEET_DATA, useValue: flow }],
    });
    return { flow, rendered };
  }

  it('asks to confirm the name and says what will be shared', async () => {
    const { flow, rendered } = await setup({});
    expect(screen.getByRole('img', { name: 'Sam Becker' })).toBeTruthy();
    expect(screen.getByText(/wann ihr ein Training startet/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Verbinden' }));
    expect(flow.confirm).toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(flow.cancel).toHaveBeenCalled();
    await expectNoA11yViolations(rendered.container);
  });

  it('waits for the other side with the remaining time', async () => {
    await setup({ phase: 'waiting' });
    expect(screen.getByRole('status').textContent).toMatch(/Warte auf Sam … .*noch 1:48/);
    expect(screen.queryByRole('button', { name: 'Verbinden' })).toBeNull();
  });

  it('shows the success with a check mark', async () => {
    const { flow, rendered } = await setup({ phase: 'success' });
    expect(screen.getByRole('status').textContent).toContain('Verbunden mit Sam');
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(flow.finish).toHaveBeenCalled();
    await expectNoA11yViolations(rendered.container);
  });

  it.each([
    ['expired', 'qr', 'Code abgelaufen', 'Neu scannen'],
    ['expired', 'code', 'Code abgelaufen', 'Neu eingeben'],
    ['deadline', 'qr', 'Zeit abgelaufen', 'Noch einmal versuchen'],
    ['notConnected', 'display', 'Nicht verbunden', 'Noch einmal versuchen'],
    ['limit', 'qr', 'Höchstens 100 Kontrahenten', 'Schließen'],
    ['unavailable', 'code', 'Verbinden ist gerade nicht möglich', 'Schließen'],
    ['offline', 'qr', 'Keine Internetverbindung', 'Schließen'],
  ] as const)('shows %s (%s) with its action', async (error, via, title, action) => {
    const { flow } = await setup({ phase: 'error', error, via });
    expect(screen.getByRole('alert').textContent).toContain(title);
    fireEvent.click(screen.getByRole('button', { name: action }));
    expect(flow.retry).toHaveBeenCalled();
  });
});

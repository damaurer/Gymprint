import { signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalEndSheet } from './rival-end-sheet';
import { RivalReportSheet } from './rival-report-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

function providers(data: unknown, close: ReturnType<typeof vi.fn>) {
  return [
    provideTestTranslations(),
    { provide: SHEET_DATA, useValue: data },
    { provide: SheetRef, useValue: { close } },
    { provide: ConnectivityService, useValue: { online: signal(true), offline: signal(false) } },
  ];
}

describe('RivalEndSheet (#120)', () => {
  it('nennt die Folgen des Beendens und bestätigt', async () => {
    const close = vi.fn();
    const view = await render(RivalEndSheet, {
      providers: providers({ mode: 'end', name: 'Sam', fullName: 'Sam Berger' }, close),
    });
    expect(screen.getByRole('heading', { name: 'Verbindung mit Sam beenden?' })).toBeTruthy();
    expect(screen.getByText('Euer gemeinsamer Verlauf wird gelöscht')).toBeTruthy();
    expect(screen.getByText(/nur wieder persönlich per Code/)).toBeTruthy();
    await expectNoA11yViolations(view.container);
    fireEvent.click(screen.getByRole('button', { name: 'Verbindung beenden' }));
    expect(close).toHaveBeenCalledWith(true);
  });

  it('erklärt Blockieren und bricht ab', async () => {
    const close = vi.fn();
    await render(RivalEndSheet, {
      providers: providers({ mode: 'block', name: 'Sam', fullName: 'Sam Berger' }, close),
    });
    expect(screen.getByRole('heading', { name: 'Sam blockieren?' })).toBeTruthy();
    expect(screen.getByText(/Blockierte Personen/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(close).toHaveBeenCalledWith(false);
  });
});

describe('RivalReportSheet (#120)', () => {
  it('sendet erst mit Anlass, mit Beschreibung und „danach beenden“', async () => {
    const close = vi.fn();
    const view = await render(RivalReportSheet, {
      providers: providers({ name: 'Sam', connected: true }, close),
    });
    const send = screen.getByRole('button', { name: 'Meldung senden' }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Falscher Name' }));
    fireEvent.input(screen.getByRole('textbox', { name: /kurz beschreiben/ }), {
      target: { value: 'kein echter Name' },
    });
    expect(
      (screen.getByRole('checkbox', { name: /danach beenden/ }) as HTMLInputElement).checked,
    ).toBe(true);
    await expectNoA11yViolations(view.container);
    fireEvent.click(send);
    expect(close).toHaveBeenCalledWith({ reason: 'name', note: 'kein echter Name', end: true });
  });

  it('bietet ohne Verbindung kein Beenden an', async () => {
    const close = vi.fn();
    await render(RivalReportSheet, {
      providers: providers({ name: 'Sam', connected: false }, close),
    });
    expect(screen.queryByRole('checkbox')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Anderes' }));
    fireEvent.click(screen.getByRole('button', { name: 'Meldung senden' }));
    expect(close).toHaveBeenCalledWith({ reason: 'other', note: '', end: false });
  });
});

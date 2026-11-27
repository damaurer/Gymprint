import { computed, signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';

import { LocalStore, STORAGE_MANAGER } from '../../core/offline/local-store.service';
import { PAGE_RELOAD } from '../../core/pwa/pwa-update.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { StorageSettings } from './storage';

describe('StorageSettings', () => {
  it('shows usage and persistence', async () => {
    const { container } = await render(StorageSettings, {
      providers: [
        provideTestTranslations(),
        {
          provide: STORAGE_MANAGER,
          useValue: {
            estimate: () => Promise.resolve({ usage: 2_500_000, quota: 120_000_000 }),
            persisted: () => Promise.resolve(true),
          },
        },
      ],
    });

    expect(await screen.findByText('Belegt: 2,5 MB von 120 MB')).toBeTruthy();
    expect(screen.getByText(/Dauerhafter Speicher ist aktiv/)).toBeTruthy();
    expect(screen.getByText('Alle Änderungen sind übertragen.')).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('says so when the browser does not report storage', async () => {
    await render(StorageSettings, {
      providers: [provideTestTranslations(), { provide: STORAGE_MANAGER, useValue: null }],
    });

    expect(await screen.findByText(/verrät nicht, wie viel Platz/)).toBeTruthy();
  });

  it('asks the browser for persistent storage on request', async () => {
    const persist = vi.fn(() => Promise.resolve(true));
    await render(StorageSettings, {
      providers: [
        provideTestTranslations(),
        {
          provide: STORAGE_MANAGER,
          useValue: {
            estimate: () => Promise.resolve({ usage: 1, quota: 2 }),
            persisted: () => Promise.resolve(false),
            persist,
          },
        },
      ],
    });

    fireEvent.click(await screen.findByRole('button', { name: 'Dauerhaft speichern' }));
    await vi.waitFor(() => expect(persist).toHaveBeenCalled());
    expect(await screen.findByText(/Dauerhafter Speicher ist aktiv/)).toBeTruthy();
  });

  it('warns about changes that are not sent before deleting offline data', async () => {
    const reload = vi.fn();
    const confirm = vi.fn(() => Promise.resolve(true));
    await render(StorageSettings, {
      providers: [
        provideTestTranslations(),
        { provide: STORAGE_MANAGER, useValue: null },
        { provide: PAGE_RELOAD, useValue: reload },
        { provide: ConfirmService, useValue: { confirm } },
      ],
    });
    const store = (await import('@angular/core/testing')).TestBed.inject(LocalStore);
    vi.spyOn(store, 'pendingCount').mockResolvedValue(3);
    const discard = vi.spyOn(store, 'discardLocalData').mockResolvedValue();

    fireEvent.click(screen.getByRole('button', { name: 'Offline-Daten löschen' }));
    await vi.waitFor(() => expect(reload).toHaveBeenCalled());
    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        message: expect.stringContaining('Noch 3 Änderungen sind nicht übertragen') as string,
        confirmLabel: 'Trotzdem löschen',
      }),
    );
    expect(discard).toHaveBeenCalled();
  });
  it('deletes offline data only online, because the app would not start without a copy', async () => {
    const online = signal(false);
    await render(StorageSettings, {
      providers: [
        provideTestTranslations(),
        { provide: STORAGE_MANAGER, useValue: null },
        { provide: ConnectivityService, useValue: { online, offline: computed(() => !online()) } },
      ],
    });

    const button = screen.getByRole('button', { name: 'Offline-Daten löschen' });
    expect((button as HTMLButtonElement).disabled).toBe(true);
    expect(
      await screen.findByText(/Ohne Verbindung könnte die App danach nicht mehr starten/),
    ).toBeTruthy();
  });
});

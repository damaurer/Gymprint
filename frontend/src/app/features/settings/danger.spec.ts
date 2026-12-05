import { Type, computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { UserDataService } from '../../core/data/user-data.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { DangerSettings } from './danger';
import { DataSettings } from './data';

async function setup<T>(component: Type<T>, isOnline = true) {
  const online = signal(isOnline);
  const userData = {
    deleteAccount: vi.fn().mockResolvedValue(true),
    exportData: vi.fn().mockResolvedValue('server'),
    refreshMirror: vi.fn().mockResolvedValue(undefined),
  };
  const view = await render(component, {
    providers: [
      provideTestTranslations(),
      { provide: UserDataService, useValue: userData },
      { provide: ConnectivityService, useValue: { online, offline: computed(() => !online()) } },
    ],
  });
  return { view, userData, online, toasts: TestBed.inject(ToastService) };
}

describe('DangerSettings', () => {
  it('starts the double confirmation from the danger zone', async () => {
    const { view, userData } = await setup(DangerSettings);

    fireEvent.click(screen.getByRole('button', { name: 'Konto löschen' }));
    expect(userData.deleteAccount).toHaveBeenCalled();
    await expectNoA11yViolations(view.container);
  });

  it('is disabled and explained without a connection', async () => {
    const { view, userData } = await setup(DangerSettings, false);
    view.fixture.detectChanges();

    const button = screen.getByRole('button', { name: 'Konto löschen' });
    expect(button.hasAttribute('disabled')).toBe(true);
    expect(screen.getByText('Konto löschen geht nur mit Verbindung.')).toBeTruthy();
    expect(userData.deleteAccount).not.toHaveBeenCalled();
  });

  it('stays disabled when the connection drops during a failed deletion', async () => {
    const { view, userData, online } = await setup(DangerSettings);
    let fail!: (error: Error) => void;
    userData.deleteAccount.mockReturnValue(new Promise((_, reject) => (fail = reject)));

    fireEvent.click(screen.getByRole('button', { name: 'Konto löschen' }));
    online.set(false);
    view.fixture.detectChanges();
    fail(new Error('offline'));
    await vi.waitFor(() => {
      view.fixture.detectChanges();
      expect(screen.getByRole('button', { name: 'Konto löschen' }).hasAttribute('disabled')).toBe(
        true,
      );
      expect(userData.deleteAccount).toHaveBeenCalledTimes(1);
    });
    await new Promise((resolve) => setTimeout(resolve));
    view.fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Konto löschen' }).hasAttribute('disabled')).toBe(
      true,
    );
  });

  it('reports a failed deletion', async () => {
    const { userData, toasts } = await setup(DangerSettings);
    userData.deleteAccount.mockRejectedValue(new Error('503'));
    const show = vi.spyOn(toasts, 'show');

    fireEvent.click(screen.getByRole('button', { name: 'Konto löschen' }));
    await vi.waitFor(() =>
      expect(show).toHaveBeenCalledWith(expect.stringContaining('nicht löschen')),
    );
  });
});

describe('DataSettings', () => {
  it('refreshes the mirror and exports with a confirmation toast', async () => {
    const { view, userData, toasts } = await setup(DataSettings);
    const show = vi.spyOn(toasts, 'show');
    expect(userData.refreshMirror).toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: 'Daten exportieren' }));
    await vi.waitFor(() => expect(show).toHaveBeenCalledWith('Export heruntergeladen.'));
    await expectNoA11yViolations(view.container);
  });

  it('stays available offline and says where the file comes from', async () => {
    const { userData, toasts } = await setup(DataSettings, false);
    userData.exportData.mockResolvedValue('deviceWithoutMirror');
    const show = vi.spyOn(toasts, 'show');

    expect(screen.getByText(/Ohne Verbindung entsteht die Datei/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Daten exportieren' }));
    await vi.waitFor(() =>
      expect(show).toHaveBeenCalledWith(
        expect.stringContaining('Profil und Einwilligungen fehlen'),
      ),
    );
  });
});

import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ProgramService } from '../../core/program/program.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { SettingsService } from '../../core/settings/settings.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Settings } from './settings';

describe('Settings', () => {
  beforeEach(() => localStorage.clear());

  async function setup(authorities: string[] = []) {
    const view = await render(Settings, {
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
        {
          provide: AccountService,
          useValue: {
            account: signal({
              id: 'p1',
              login: 'sportler1',
              name: 'Sportler Eins',
              email: null,
              authorities,
              appVersion: '0.4.0',
              links: { account: 'https://sso.example.org/account', feedback: null },
            }),
            sessionExpired: signal(false),
          },
        },
      ],
    });
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/settings/statistics').flush({ workouts: 142, plans: 3, exercises: 5 });
    http.match('/api/account/consent').forEach((request) => request.flush({}));
    http.match('/api/invitations').forEach((request) => request.flush({ quota: 0 }));
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    return view;
  }

  it('shows the groups of the artboard with statistics, coach, training, app, account and help', async () => {
    const { container } = await setup();

    for (const group of [
      'KI-Trainer',
      'Training',
      'App und Daten',
      'Konto',
      'Hilfe und Rechtliches',
      'Gefahrenbereich',
    ])
      expect(screen.getByRole('heading', { level: 2, name: group })).toBeTruthy();
    const statistics = screen.getByTestId('settings-statistics');
    expect(statistics.textContent).toContain('142');
    expect(statistics.textContent).toContain('Pläne');
    expect(statistics.textContent).toContain('Eigene Übungen');
    expect(screen.getByRole('link', { name: /Konto bei der Anmeldung verwalten/ })).toBeTruthy();
    expect(screen.queryByRole('link', { name: 'Administration' })).toBeNull();
    expect(screen.getByText('0.4.0')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Daten exportieren' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Konto löschen' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('switches the coach off for all devices and vibration only for this one', async () => {
    await setup();
    const update = vi.spyOn(TestBed.inject(SettingsService), 'update').mockResolvedValue();

    fireEvent.click(screen.getByRole('switch', { name: /KI-Trainer verwenden/ }));
    expect(update).toHaveBeenCalledWith({ aiEnabled: false });

    fireEvent.click(screen.getByRole('switch', { name: /Anstrengung je Satz/ }));
    expect(update).toHaveBeenLastCalledWith({ logEffort: true });

    fireEvent.click(screen.getByRole('switch', { name: /Vibration/ }));
    expect(TestBed.inject(DeviceSettingsService).vibration()).toBe(false);
    expect(update).toHaveBeenCalledTimes(2);
  });

  it('switches the automatic program update on, which is off by default (#109)', async () => {
    await setup();
    const update = vi.spyOn(TestBed.inject(ProgramService), 'setAutoUpdate').mockResolvedValue();
    const toggle = screen.getByRole('switch', { name: /Programm automatisch nach Leistung/ });
    expect((toggle as HTMLInputElement).checked).toBe(false);
    fireEvent.click(toggle);
    expect(update).toHaveBeenCalledWith(true);
  });

  it('offers the administration only to administrators', async () => {
    await setup(['ROLE_ADMIN', 'ROLE_USER']);
    expect(screen.getByRole('link', { name: 'Administration' })).toBeTruthy();
  });
});

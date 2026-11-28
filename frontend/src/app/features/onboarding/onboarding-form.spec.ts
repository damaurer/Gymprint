import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AccountService } from '../../core/auth/account.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import {
  INDEXED_DB,
  LOCAL_NOW,
  LocalStore,
  STORAGE_MANAGER,
} from '../../core/offline/local-store.service';
import { SyncService } from '../../core/offline/sync.service';
import { FITNESS_PROFILE_ENTITY } from '../../core/profile/profile';
import { OnboardingForm } from './onboarding-form';

const OWNER = '11111111-1111-4111-8111-111111111111';

async function setup() {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: false,
    media: query,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const currentGym = { consent: signal(false), setConsent: vi.fn(() => Promise.resolve()) };
  const view = await render(OnboardingForm, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-28T10:00:00Z') },
      { provide: AccountService, useValue: { account: signal({ id: OWNER }) } },
      { provide: SyncService, useValue: { sync: vi.fn(() => Promise.resolve()) } },
      { provide: CurrentGymService, useValue: currentGym },
    ],
    configureTestBed: () => {
      TestBed.inject(ConnectivityService).markUnreachable();
    },
  });
  const db = (await TestBed.inject(LocalStore).open(OWNER))!;
  return { view, db, currentGym };
}

describe('OnboardingForm', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  it('writes the same fields as the conversation offline, marked as coming from the form', async () => {
    const { db, currentGym, view } = await setup();
    expect(screen.getByTestId('onboarding-form-step').textContent).toContain('Schritt 1 von 6');
    const next = screen.getByRole('button', { name: 'Weiter' });
    expect((next as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Muskelaufbau' }));
    await expectNoA11yViolations(view.container);
    fireEvent.click(next);

    fireEvent.click(await screen.findByRole('button', { name: /Fortgeschritten/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));

    await screen.findByText('Wie oft und wie lange möchtest du trainieren?');
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));

    // Gym überspringen
    await screen.findByText('Wo trainierst du?');
    fireEvent.click(screen.getByRole('button', { name: 'Überspringen' }));

    fireEvent.click(await screen.findByRole('button', { name: 'Ja, Gym erkennen' }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));

    expect(await screen.findByTestId('onboarding-form-offline')).toBeTruthy();
    expect(currentGym.setConsent).toHaveBeenCalledWith(true);
    await vi.waitFor(async () => expect(await db.outbox.count()).toBe(3));
    const outbox = await db.outbox.toArray();
    expect(outbox.every((entry) => entry.entity === FITNESS_PROFILE_ENTITY)).toBe(true);
    expect(outbox.map((entry) => entry.patch)).toEqual([
      { mainGoal: 'hypertrophy', origin: 'form' },
      { experience: 'intermediate', origin: 'form' },
      { daysPerWeek: 3, sessionMinutes: 60, origin: 'form' },
    ]);
  });
});

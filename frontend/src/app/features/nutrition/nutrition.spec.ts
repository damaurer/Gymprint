import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../../core/auth/account.service';
import { FOOD_ENTRY_ENTITY, NUTRITION_DAY_ENTITY } from '../../core/nutrition/nutrition';
import {
  INDEXED_DB,
  LOCAL_NOW,
  LocalStore,
  STORAGE_MANAGER,
} from '../../core/offline/local-store.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Nutrition } from './nutrition';
import { NutritionEntrySheet, parseAmount } from './entry-sheet';

const OWNER = '11111111-1111-4111-8111-111111111111';
// 9 Uhr in Berlin, 8 Uhr UTC; der Test läuft in der Zeitzone des Rechners, Tage hier mittags
const NOW = new Date('2026-11-27T12:00:00');

async function setup(now: () => Date = () => NOW) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const view = await render(Nutrition, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: now },
      { provide: AccountService, useValue: { account: signal({ id: OWNER }) } },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open(OWNER))!;
  return { view, db };
}

function entry(id: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    version: 0,
    date: '2026-11-27',
    name: 'Skyr',
    kcal: 120,
    proteinG: 20,
    carbsG: 7,
    fatG: 0,
    meal: 'breakfast',
    eatenAt: '2026-11-27T07:30:00Z',
    favorite: false,
    fieldClock: {},
    ...overrides,
  };
}

describe('Nutrition', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('shows remaining calories, macros and the entries grouped by meal', async () => {
    const { view, db } = await setup();
    await db
      .records(FOOD_ENTRY_ENTITY)
      .bulkPut([
        entry('e1'),
        entry('e2', { name: 'Reis mit Huhn', kcal: 680, proteinG: 45, meal: 'lunch' }),
        entry('e3', { date: '2026-11-26', name: 'Pizza', kcal: 900 }),
      ]);

    await waitFor(() => expect(screen.getAllByTestId('nutrition-entry')).toHaveLength(2));
    expect(screen.getByTestId('nutrition-day').textContent).toContain('Heute');
    // 2.500 − 120 − 680
    expect(screen.getByTestId('nutrition-remaining').textContent).toBe('1.700');
    expect(within(screen.getByTestId('nutrition-meal-breakfast')).getByText('Skyr')).toBeTruthy();
    expect(
      within(screen.getByTestId('nutrition-meal-lunch')).getByText('Reis mit Huhn'),
    ).toBeTruthy();
    expect(screen.getByRole('progressbar', { name: 'Protein' }).getAttribute('aria-valuenow')).toBe(
      '36',
    );
    // „Häufig“ zeigt erst Wiederholtes oder Favoriten
    expect(screen.queryByTestId('nutrition-frequent')).toBeNull();
    await expectNoA11yViolations(view.container);
  });

  it('adds water in steps beyond the goal and takes the last step back', async () => {
    const { db } = await setup();
    await waitFor(() => expect(screen.getByTestId('nutrition-empty')).toBeTruthy());

    for (let i = 0; i < 3; i++)
      fireEvent.click(screen.getByRole('button', { name: /^1.000.ml Wasser hinzufügen$/ }));
    fireEvent.click(screen.getByRole('button', { name: /^250.ml Wasser hinzufügen$/ }));
    await waitFor(() =>
      expect(screen.getByTestId('nutrition-water-amount').textContent).toMatch(/^3,3.l$/),
    );
    expect(screen.getByRole('progressbar', { name: 'Wasser' }).getAttribute('aria-valuenow')).toBe(
      '100',
    );

    fireEvent.click(screen.getByRole('button', { name: /^250.ml Wasser zurücknehmen$/ }));
    await waitFor(() =>
      expect(screen.getByTestId('nutrition-water-amount').textContent).toMatch(/^3.l$/),
    );
    expect(screen.queryByTestId('nutrition-water-undo')).toBeNull();
    const days = await db.records(NUTRITION_DAY_ENTITY).toArray();
    expect(days).toEqual([expect.objectContaining({ date: '2026-11-27', waterMl: 3000 })]);
  });

  it('books water on the new day when the page stays open past midnight', async () => {
    let now = new Date('2026-11-27T23:58:00');
    const { db } = await setup(() => now);
    await waitFor(() => expect(screen.getByTestId('nutrition-empty')).toBeTruthy());

    now = new Date('2026-11-28T00:15:00');
    fireEvent.click(screen.getByRole('button', { name: /^250.ml Wasser hinzufügen$/ }));
    await waitFor(() =>
      expect(screen.getByTestId('nutrition-water-amount').textContent).toMatch(/^250.ml$/),
    );
    expect(await db.records(NUTRITION_DAY_ENTITY).toArray()).toEqual([
      expect.objectContaining({ date: '2026-11-28', waterMl: 250 }),
    ]);
    expect(screen.getByTestId('nutrition-day').textContent).toContain('Heute');
  });

  it('goes to earlier days and not past today', async () => {
    const { db } = await setup();
    await db.records(FOOD_ENTRY_ENTITY).put(entry('e3', { date: '2026-11-26', name: 'Pizza' }));
    await waitFor(() => expect(screen.getByTestId('nutrition-empty')).toBeTruthy());
    expect(
      (screen.getByRole('button', { name: 'Nächster Tag' }) as HTMLButtonElement).disabled,
    ).toBe(true);

    fireEvent.click(screen.getByRole('button', { name: 'Vorheriger Tag' }));
    await waitFor(() =>
      expect(screen.getByTestId('nutrition-day').textContent).toContain('Gestern'),
    );
    expect(screen.getByText('Pizza')).toBeTruthy();
    expect(
      (screen.getByRole('button', { name: 'Nächster Tag' }) as HTMLButtonElement).disabled,
    ).toBe(false);
  });

  it('re-adds a frequent food with one tap', async () => {
    const { db } = await setup();
    await db
      .records(FOOD_ENTRY_ENTITY)
      .bulkPut([entry('e1', { date: '2026-11-25' }), entry('e2', { date: '2026-11-26' })]);
    await waitFor(() => expect(screen.getByTestId('nutrition-frequent')).toBeTruthy());

    fireEvent.click(screen.getByRole('button', { name: /^Skyr, 120.kcal, erneut eintragen$/ }));
    await waitFor(() => expect(screen.getAllByTestId('nutrition-entry')).toHaveLength(1));
    const today = (await db.records(FOOD_ENTRY_ENTITY).toArray()).filter(
      (record) => record['date'] === '2026-11-27',
    );
    expect(today).toEqual([expect.objectContaining({ name: 'Skyr', kcal: 120, proteinG: 20 })]);
  });
});

describe('parseAmount', () => {
  it.each([
    ['', null],
    ['12', 12],
    ['12,5', 12.5],
    [' 12.5 ', 12.5],
    ['1,2,3', Number.NaN],
    ['-3', Number.NaN],
  ] as const)('reads „%s“', (text, expected) => {
    expect(parseAmount(text)).toEqual(expected);
  });
});

describe('NutritionEntrySheet', () => {
  it('only saves a valid entry and keeps comma decimals', async () => {
    const close = vi.fn();
    const { SheetRef, SHEET_DATA } = await import('../../shared/ui/sheet/sheet-ref');
    const view = await render(NutritionEntrySheet, {
      providers: [
        provideTestTranslations(),
        { provide: SheetRef, useValue: { close } },
        { provide: SHEET_DATA, useValue: { meal: 'lunch' } },
      ],
    });

    fireEvent.click(screen.getByTestId('nutrition-entry-save'));
    expect(close).not.toHaveBeenCalled();
    expect(
      screen.getByText('Bitte eine Bezeichnung mit höchstens 80 Zeichen eingeben.'),
    ).toBeTruthy();

    fireEvent.input(screen.getByLabelText(/Was\?/), { target: { value: 'Linsen' } });
    fireEvent.input(screen.getByLabelText(/Kalorien/), { target: { value: '350' } });
    fireEvent.input(screen.getByLabelText(/Protein/), { target: { value: '24,5' } });
    fireEvent.click(screen.getByTestId('nutrition-entry-save'));

    expect(close).toHaveBeenCalledWith({
      action: 'save',
      input: { name: 'Linsen', meal: 'lunch', kcal: 350, proteinG: 24.5, carbsG: null, fatG: null },
    });
    expect(screen.queryByTestId('nutrition-entry-delete')).toBeNull();
    await expectNoA11yViolations(view.container);
  });
});

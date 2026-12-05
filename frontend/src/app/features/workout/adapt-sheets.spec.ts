import type { Type } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ReplaceSheet, type ReplaceSheetData } from './replace-sheet';
import { SkipSheet } from './skip-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

async function sheet<T>(component: Type<T>, data: unknown) {
  const close = vi.fn();
  const result = await render(component, {
    providers: [
      provideTestTranslations(),
      { provide: SheetRef, useValue: { close } },
      { provide: SHEET_DATA, useValue: data },
    ],
  });
  return { ...result, close };
}

describe('SkipSheet (#72, TrainingUeberspringen)', () => {
  it('überspringt mit einem Tippen auf den Grund, mit freiwilliger Notiz', async () => {
    const { container, close } = await sheet(SkipSheet, { name: 'Latzug' });
    expect(screen.getByRole('heading', { name: 'Übung überspringen' })).toBeTruthy();
    expect(screen.getByText('Warum überspringst du Latzug?')).toBeTruthy();
    for (const name of ['Gerät belegt', 'Gerät defekt', 'Nicht vorhanden', 'Einfach überspringen'])
      expect(screen.getByRole('button', { name })).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.input(screen.getByLabelText('Notiz (optional)'), { target: { value: ' Kabel ab ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gerät defekt' }));
    expect(close).toHaveBeenCalledWith({ reason: 'equipment_broken', note: 'Kabel ab' });
  });

  it('ohne Notiz nur mit Grund', async () => {
    const { close } = await sheet(SkipSheet, { name: 'Latzug' });
    fireEvent.click(screen.getByRole('button', { name: 'Einfach überspringen' }));
    expect(close).toHaveBeenCalledWith({ reason: 'other' });
  });
});

describe('ReplaceSheet (#72)', () => {
  const original = {
    id: 'bench',
    movementPattern: 'horizontal_press',
    muscleGroups: ['chest'],
  } as LibraryExercise;
  const pushup = {
    id: 'pushup',
    nameDe: 'Liegestütz',
    nameEn: 'Push-up',
    movementPattern: 'horizontal_press',
    muscleGroups: ['chest'],
    equipment: 'bodyweight',
  } as LibraryExercise;

  it('zeigt Vorschläge mit Begründung als Text und gibt die Wahl zurück', async () => {
    const data: ReplaceSheetData = { name: 'Bankdrücken', original, candidates: [pushup] };
    const { container, close } = await sheet(ReplaceSheet, data);
    const option = screen.getByRole('button', { name: /Liegestütz/ });
    expect(option.textContent).toContain('gleiches Bewegungsmuster');
    expect(option.textContent).toContain('gleiche Muskelgruppe');
    await expectNoA11yViolations(container);
    fireEvent.click(option);
    expect(close).toHaveBeenCalledWith({ exerciseId: 'pushup' });
  });

  it('bietet ohne Vorschläge die Suche', async () => {
    const { close } = await sheet(ReplaceSheet, { name: 'X', original: null, candidates: [] });
    expect(screen.getByTestId('replace-none')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Andere Übung suchen' }));
    expect(close).toHaveBeenCalledWith({ search: true });
  });
});

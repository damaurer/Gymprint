import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { TrackingTypeSheet, type TrackingTypeSheetData } from './tracking-type-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

async function setup(data: Partial<TrackingTypeSheetData> = {}) {
  const close = vi.fn();
  const result = await render(TrackingTypeSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SheetRef, useValue: { close } },
      {
        provide: SHEET_DATA,
        useValue: {
          name: 'Latzug breit',
          types: ['reps_weight', 'reps_assisted'],
          current: 'reps_weight',
          unilateral: false,
          ...data,
        },
      },
    ],
  });
  return { ...result, close };
}

describe('TrackingTypeSheet', () => {
  it('offers only the allowed types with an explanation and marks the current one', async () => {
    const { container } = await setup();
    expect(screen.getByText('Welche Werte du bei Latzug breit pro Satz erfasst.')).toBeTruthy();
    const options = screen.getAllByRole('button');
    expect(options.map((option) => option.getAttribute('data-type'))).toEqual([
      'reps_weight',
      'reps_assisted',
    ]);
    expect(options[0]?.getAttribute('aria-current')).toBe('true');
    expect(options[1]?.textContent).toContain('Weniger ist Fortschritt');
    await expectNoA11yViolations(container);
  });

  it('returns the chosen type and keeps per side only where the type allows it', async () => {
    const { close } = await setup({ types: ['reps_weight', 'interval'], unilateral: true });
    fireEvent.click(screen.getByRole('button', { name: /^Intervall/ }));
    expect(close).toHaveBeenCalledWith({ type: 'interval', unilateral: false });
  });

  it('switches values per side for the current type', async () => {
    const { close } = await setup();
    fireEvent.click(screen.getByRole('switch', { name: /Einseitig/ }));
    expect(close).toHaveBeenCalledWith({ type: 'reps_weight', unilateral: true });
  });

  it('hides the per side switch for types without sides', async () => {
    await setup({ types: ['interval'], current: 'interval' });
    expect(screen.queryByRole('switch')).toBeNull();
  });
});

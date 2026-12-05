import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { GroupTypeSheet, type GroupTypeSheetData } from './group-type-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

async function setup(data: GroupTypeSheetData) {
  const close = vi.fn();
  const result = await render(GroupTypeSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SheetRef, useValue: { close } },
      { provide: SHEET_DATA, useValue: data },
    ],
  });
  return { ...result, close };
}

describe('GroupTypeSheet', () => {
  it('offers superset, circuit, AMRAP and EMOM with an explanation', async () => {
    const { container, close } = await setup({ count: 3 });
    expect(screen.getByText('Wie die 3 Übungen im Training ablaufen.')).toBeTruthy();
    const options = screen.getAllByRole('button');
    expect(options.map((option) => option.getAttribute('data-group-type'))).toEqual([
      'superset',
      'circuit',
      'amrap',
      'emom',
    ]);
    expect(options[2]?.textContent).toContain('So viele Runden wie möglich');
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: /^AMRAP/ }));
    expect(close).toHaveBeenCalledWith('amrap');
  });

  it('locks superset and circuit for a single exercise and marks the current type', async () => {
    const { close } = await setup({ count: 1, current: 'emom' });
    const superset = screen.getByRole('button', { name: /^Supersatz/ });
    expect(superset).toHaveProperty('disabled', true);
    expect(superset.textContent).toContain('Braucht mindestens zwei Übungen.');
    fireEvent.click(superset);
    expect(close).not.toHaveBeenCalled();
    expect(screen.getByRole('button', { name: /^EMOM/ }).getAttribute('aria-current')).toBe('true');
  });
});

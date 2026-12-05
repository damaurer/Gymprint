import { fireEvent, render, screen } from '@testing-library/angular';

import { provideTestTranslations } from '../../../testing/translations';
import { EndSheet, type EndSheetData, toLocalInput } from './end-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

async function setup(data: EndSheetData) {
  const close = vi.fn();
  await render(EndSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SheetRef, useValue: { close } },
      { provide: SHEET_DATA, useValue: data },
    ],
  });
  return { close };
}

const data: EndSheetData = {
  startedAt: '2026-11-26T17:00:12.000Z',
  endedAt: '2026-11-26T18:30:47.000Z',
  lastSetEnd: '2026-11-26T18:05:35.000Z',
  now: new Date('2026-11-27T08:00:00Z'),
};

describe('EndSheet', () => {
  it('keeps the current end to the second when the minute was not changed', async () => {
    const { close } = await setup(data);
    fireEvent.click(screen.getByTestId('end-save'));
    expect(close).toHaveBeenCalledWith(data.endedAt);
  });

  it('takes the end of the last set to the second, not before it', async () => {
    const { close } = await setup(data);
    fireEvent.click(screen.getByTestId('end-last-set'));
    fireEvent.click(screen.getByTestId('end-save'));
    expect(close).toHaveBeenCalledWith(data.lastSetEnd);
  });

  it('takes a newly typed minute as it is', async () => {
    const { close } = await setup(data);
    const value = toLocalInput('2026-11-26T18:15:00.000Z');
    fireEvent.input(screen.getByTestId('end-input'), { target: { value } });
    fireEvent.click(screen.getByTestId('end-save'));
    expect(close).toHaveBeenCalledWith(new Date(value).toISOString());
  });
});

import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { EquipmentPhotoService } from '../../core/gyms/equipment-photo.service';
import type { FoodPhotoResult } from '../../core/nutrition/food-photo';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { FoodPhotoSheet } from './food-photo-sheet';

const RESULT: FoodPhotoResult = {
  foods: [
    {
      name: 'Reis',
      grams: 180,
      per100: [
        {
          source: 'usda',
          name: 'Rice, white, cooked',
          url: 'https://fdc.nal.usda.gov/food-details/12/nutrients',
          kcal: 129,
          proteinG: 2.7,
          carbsG: 27.5,
          fatG: 0.3,
        },
        {
          source: 'estimate',
          name: null,
          url: null,
          kcal: 150,
          proteinG: 3,
          carbsG: 30,
          fatG: 1,
        },
      ],
    },
    {
      name: 'Soße',
      grams: 50,
      per100: [
        {
          source: 'estimate',
          name: null,
          url: null,
          kcal: 100,
          proteinG: null,
          carbsG: null,
          fatG: null,
        },
      ],
    },
  ],
};

async function open() {
  const close = vi.fn();
  const { container } = await render(FoodPhotoSheet, {
    providers: [
      provideTestTranslations(),
      provideHttpClient(),
      provideHttpClientTesting(),
      {
        provide: ConnectivityService,
        useValue: { online: signal(true), offline: signal(false), markUnreachable: vi.fn() },
      },
      {
        provide: EquipmentPhotoService,
        useValue: {
          prepare: async (file: Blob) =>
            new Blob([await file.arrayBuffer()], { type: 'image/jpeg' }),
        },
      },
      { provide: SHEET_DATA, useValue: { meal: 'lunch' } },
      { provide: SheetRef, useValue: { close } },
    ],
  });
  return { container, close, http: TestBed.inject(HttpTestingController) };
}

async function photo(http: HttpTestingController) {
  const input = screen.getByTestId('food-photo-file') as HTMLInputElement;
  const file = new File([new Uint8Array([0xff, 0xd8, 0xff, 0xd9])], 'essen.jpg', {
    type: 'image/jpeg',
  });
  Object.defineProperty(input, 'files', { value: [file], configurable: true });
  fireEvent.change(input);
  return vi.waitFor(() => http.expectOne('/api/ai/food-photo'));
}

describe('FoodPhotoSheet', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn().mockReturnValue('blob:preview');
    URL.revokeObjectURL = vi.fn();
  });

  it('shows foods with source, recalculates for the amount and returns the entries', async () => {
    const { container, close, http } = await open();
    await expectNoA11yViolations(container);
    const request = await photo(http);
    expect(request.request.headers.get('Content-Type')).toBe('image/jpeg');
    request.flush(RESULT);

    await vi.waitFor(() => expect(screen.getAllByTestId('food-photo-row')).toHaveLength(2));
    expect(
      screen.getByRole('link', { name: 'USDA FoodData Central' }).getAttribute('href'),
    ).toContain('fdc.nal.usda.gov');
    expect(screen.getByText('Geschätzt, ohne Quelle')).toBeTruthy();
    expect(screen.getByTestId('food-photo-sum').textContent).toContain('282');
    await expectNoA11yViolations(container);

    const grams = screen.getAllByTestId('food-photo-grams')[0] as HTMLInputElement;
    // Leeres Feld: bleibt leer, Eintragen gesperrt
    fireEvent.input(grams, { target: { value: '' } });
    await vi.waitFor(() =>
      expect((screen.getByTestId('food-photo-confirm') as HTMLButtonElement).disabled).toBe(true),
    );
    expect(grams.value).toBe('');
    fireEvent.input(grams, { target: { value: '200' } });
    // Andere Werte wählen und das zweite Lebensmittel weglassen
    fireEvent.change(screen.getByTestId('food-photo-source'), { target: { value: '1' } });
    fireEvent.click(screen.getByRole('checkbox', { name: 'Soße eintragen' }));
    await vi.waitFor(() =>
      expect(screen.getByTestId('food-photo-sum').textContent).toContain('300'),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Eintragen' }));
    expect(close).toHaveBeenCalledWith([
      { name: 'Reis (200 g)', kcal: 300, proteinG: 6, carbsG: 60, fatG: 2, meal: 'lunch' },
    ]);
  });

  it('says why recognition failed or that there is no food', async () => {
    const { http } = await open();
    (await photo(http)).flush({}, { status: 503, statusText: 'Unavailable' });
    await vi.waitFor(() =>
      expect(screen.getByTestId('food-photo-error').textContent).toContain('von Hand'),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Anderes Foto' }));
    await vi.waitFor(() => screen.getByTestId('food-photo-camera'));
    (await photo(http)).flush({ foods: [] });
    await vi.waitFor(() => screen.getByTestId('food-photo-none'));
  });
});

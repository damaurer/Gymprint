import { render, screen } from '@testing-library/angular';

import { STORAGE_MANAGER } from '../../core/offline/local-store.service';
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
});

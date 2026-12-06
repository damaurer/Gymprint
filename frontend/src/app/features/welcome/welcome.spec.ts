import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Welcome } from './welcome';

describe('Welcome', () => {
  beforeEach(() => {
    vi.stubGlobal('matchMedia', () => ({
      matches: false,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
  });

  afterEach(() => vi.unstubAllGlobals());

  async function renderWelcome(login?: string) {
    return render(Welcome, {
      inputs: login ? { login } : {},
      providers: [
        provideRouter([]),
        provideTestTranslations(),
        { provide: AccountService, useValue: { login: vi.fn() } },
      ],
    });
  }

  it('zeigt ohne Fehler keinen Hinweis', async () => {
    await renderWelcome();

    expect(screen.getByRole('button', { name: 'Anmelden' })).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('meldet eine fehlgeschlagene Anmeldung und bietet sie erneut an', async () => {
    const { container } = await renderWelcome('failed');

    expect(screen.getByRole('alert').textContent).toContain('Die Anmeldung hat nicht geklappt.');
    expect(screen.getByRole('button', { name: 'Anmelden' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });
});

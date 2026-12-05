import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AppearanceSettings } from './appearance';

describe('AppearanceSettings', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('data-theme');
  });

  async function setup() {
    const result = await render(AppearanceSettings, { providers: [provideTestTranslations()] });
    await result.fixture.whenStable();
    return result;
  }

  it('switches language, unit and theme without reloading', async () => {
    const { container, fixture } = await setup();
    expect(screen.getByRole('heading', { name: 'Darstellung' })).toBeTruthy();
    expect(container.textContent).toContain('82,5 kg');

    fireEvent.click(screen.getByRole('radio', { name: 'lb' }));
    await fixture.whenStable();
    expect(container.textContent).toContain('181,9 lb');

    fireEvent.click(screen.getByRole('radio', { name: 'Dunkel' }));
    await fixture.whenStable();
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');

    fireEvent.click(screen.getByRole('radio', { name: 'English' }));
    await fixture.whenStable();
    expect(screen.getByRole('heading', { name: 'Appearance' })).toBeTruthy();
    expect(container.textContent).toContain('181.9 lb');
    expect(document.documentElement.lang).toBe('en');
    await expectNoA11yViolations(container);
  });
});

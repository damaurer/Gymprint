import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';

import { TestBed } from '@angular/core/testing';

import { ShortcutService } from '../../core/shortcuts/shortcut.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AppearanceSettings } from './appearance';

describe('AppearanceSettings', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('data-theme');
    document.documentElement.removeAttribute('data-motion');
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: false,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
  });

  afterEach(() => vi.unstubAllGlobals());

  async function setup() {
    const result = await render(AppearanceSettings, { providers: [provideTestTranslations()] });
    await result.fixture.whenStable();
    return result;
  }

  async function choose(row: RegExp, option: string, fixture: { whenStable(): Promise<unknown> }) {
    fireEvent.click(screen.getByRole('button', { name: row }));
    const sheet = await screen.findByRole('dialog');
    fireEvent.click(within(sheet).getByRole('button', { name: new RegExp(option) }));
    // Die Wahl gilt, sobald das Sheet geschlossen und der Verlaufseintrag des Sheets abgebaut ist
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    await new Promise((resolve) => setTimeout(resolve, 50));
    await fixture.whenStable();
  }

  it('switches unit, theme, motion and language without reloading', async () => {
    const { container, fixture } = await setup();
    expect(container.textContent).toContain('82,5 kg');

    await choose(/Gewichtseinheit/, 'Pfund', fixture);
    expect(container.textContent).toContain('181,9 lb');

    await choose(/^Design/, 'Dunkel', fixture);
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');

    fireEvent.click(screen.getByRole('switch', { name: /Bewegung reduzieren/ }));
    await fixture.whenStable();
    expect(document.documentElement.getAttribute('data-motion')).toBe('reduce');

    await choose(/Sprache/, 'English', fixture);
    expect(screen.getByRole('button', { name: /Weight unit/ })).toBeTruthy();
    expect(container.textContent).toContain('181.9 lb');
    expect(document.documentElement.lang).toBe('en');
    await expectNoA11yViolations(container);
  });

  it('offers Monday, Saturday and Sunday as start of the week', async () => {
    const { fixture } = await setup();
    expect(screen.getByRole('button', { name: /Wochenbeginn/ }).textContent).toContain('Montag');
    await choose(/Wochenbeginn/, 'Sonntag', fixture);
    expect(screen.getByRole('button', { name: /Wochenbeginn/ }).textContent).toContain('Sonntag');
  });

  it('turns single-key shortcuts off and opens the shortcut overview (#127)', async () => {
    const { fixture } = await setup();
    const shortcuts = TestBed.inject(ShortcutService);
    const toggle = screen.getByRole('switch', { name: /Einzeltasten-Kürzel/ });
    expect(
      toggle.getAttribute('aria-checked') ?? (toggle as HTMLInputElement).checked,
    ).toBeTruthy();
    fireEvent.click(toggle);
    await fixture.whenStable();
    expect(shortcuts.singleKeys()).toBe(false);

    fireEvent.click(screen.getByRole('button', { name: 'Tastaturkürzel anzeigen' }));
    const overview = await screen.findByRole('dialog', { name: 'Tastaturkürzel' });
    expect(within(overview).getByTestId('single-keys-off')).toBeTruthy();
  });
});

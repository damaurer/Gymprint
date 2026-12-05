import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { InstallHint } from './install-hint';

describe('InstallHint', () => {
  const userAgent = navigator.userAgent;

  function setUserAgent(value: string): void {
    Object.defineProperty(window.navigator, 'userAgent', { value, configurable: true });
  }

  beforeEach(() => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: false, media: query }));
  });

  afterEach(() => {
    setUserAgent(userAgent);
    vi.unstubAllGlobals();
  });

  it('offers its own install button once the browser allows it', async () => {
    const { container, fixture } = await render(InstallHint, {
      providers: [provideTestTranslations()],
    });
    expect(container.textContent?.trim()).toBe('');

    const prompt = vi.fn(async () => undefined);
    const event = Object.assign(new Event('beforeinstallprompt', { cancelable: true }), {
      prompt,
      userChoice: Promise.resolve({ outcome: 'accepted' }),
    });
    window.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
    await fixture.whenStable();

    fireEvent.click(screen.getByRole('button', { name: 'Installieren' }));
    expect(prompt).toHaveBeenCalled();
    await expectNoA11yViolations(container);
  });

  it('explains Add to Home Screen on iOS outside the installed app', async () => {
    setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) Safari/605.1.15');
    const { container } = await render(InstallHint, { providers: [provideTestTranslations()] });
    expect(screen.getByRole('heading', { name: 'App installieren' })).toBeTruthy();
    expect(screen.getByRole('list').textContent).toContain('„Zum Home-Bildschirm“');
    expect(screen.getByRole('img', { name: 'Teilen-Symbol' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('shows nothing inside the installed app', async () => {
    setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X) Safari/605.1.15');
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: true, media: query }));
    const { container } = await render(InstallHint, { providers: [provideTestTranslations()] });
    expect(container.textContent?.trim()).toBe('');
  });

  it('reports the installed app in settings', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: true, media: query }));
    await render(InstallHint, {
      providers: [provideTestTranslations()],
      inputs: { showStatus: true },
    });
    expect(screen.getByText('Gymprint ist auf diesem Gerät installiert.')).toBeTruthy();
  });
});

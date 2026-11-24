import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../testing/a11y';
import { provideTestTranslations } from '../../testing/translations';
import { AiButton } from './ai-button';
import { AiState } from './shell-state.service';

describe('AiButton', () => {
  async function setup(
    state: AiState,
    variant: 'fab' | 'entry' = 'fab',
    detail: string | null = null,
  ) {
    const longPress = vi.fn();
    const result = await render(
      `<gp-ai-button [state]="state" [variant]="variant" [detail]="detail" (longPress)="longPress()" />`,
      {
        imports: [AiButton],
        componentProperties: { state, variant, detail, longPress },
        providers: [provideTestTranslations(), provideRouter([])],
      },
    );
    return { ...result, longPress };
  }

  it.each([
    ['ready', 'KI-Trainer, bereit'],
    ['working', 'KI-Trainer, arbeitet'],
    ['action', 'KI-Trainer, Aktion nötig'],
    ['error', 'KI-Trainer, Fehler'],
  ] as const)('names the state %s as text', async (state, name) => {
    const { container } = await setup(state);
    const link = screen.getByRole('link', { name });
    expect(link.closest('gp-ai-button')?.classList).toContain(`state-${state}`);
    await expectNoA11yViolations(container);
  });

  it('shows the state as visible text in the sidebar', async () => {
    await setup('action', 'entry', 'Planvorschlag');
    expect(
      screen.getByRole('link', { name: 'KI-Trainer, Aktion nötig: Planvorschlag' }),
    ).toBeTruthy();
    expect(screen.getByText('Aktion nötig: Planvorschlag')).toBeTruthy();
  });

  it('reports a long press instead of navigating', async () => {
    vi.useFakeTimers();
    const { longPress } = await setup('ready');
    const link = screen.getByRole('link');
    fireEvent.pointerDown(link);
    vi.advanceTimersByTime(600);
    fireEvent.pointerUp(link);
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    link.dispatchEvent(click);
    expect(longPress).toHaveBeenCalledTimes(1);
    expect(click.defaultPrevented).toBe(true);
    vi.useRealTimers();
  });
});

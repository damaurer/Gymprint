import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { Tooltip } from './tooltip';

describe('Tooltip', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  async function setup() {
    const result = await render(
      `<button type="button" gpTooltip="Gewicht × Wiederholungen">Volumen</button>`,
      { imports: [Tooltip] },
    );
    return { ...result, trigger: screen.getByRole('button', { name: 'Volumen' }) };
  }

  it('shows on focus, describes the trigger and hides on Escape', async () => {
    const { trigger, fixture } = await setup();
    fireEvent.focus(trigger);
    vi.advanceTimersByTime(0);
    fixture.detectChanges();
    const tooltip = screen.getByRole('tooltip');
    expect(tooltip.textContent).toBe('Gewicht × Wiederholungen');
    expect(trigger.getAttribute('aria-describedby')).toBe(tooltip.id);

    fireEvent.keyDown(trigger, { key: 'Escape' });
    vi.advanceTimersByTime(0);
    fixture.detectChanges();
    expect(screen.queryByRole('tooltip')).toBeNull();
    expect(trigger.getAttribute('aria-describedby')).toBeNull();
  });

  it('waits before showing on hover and stays while hovered', async () => {
    const { trigger, fixture } = await setup();
    fireEvent.mouseEnter(trigger);
    vi.advanceTimersByTime(200);
    expect(screen.queryByRole('tooltip')).toBeNull();
    vi.advanceTimersByTime(100);
    const tooltip = screen.getByRole('tooltip');
    fireEvent.mouseLeave(trigger);
    fireEvent.mouseEnter(tooltip.parentElement!);
    vi.advanceTimersByTime(500);
    expect(screen.getByRole('tooltip')).toBeTruthy();
    vi.useRealTimers();
    fixture.detectChanges();
    await expectNoA11yViolations(document.body);
  });

  it('hides on Escape while only hovered, without passing the key on', async () => {
    const { trigger, fixture } = await setup();
    fireEvent.mouseEnter(trigger);
    vi.advanceTimersByTime(300);
    expect(screen.getByRole('tooltip')).toBeTruthy();
    const onBodyKey = vi.fn();
    document.body.addEventListener('keydown', onBodyKey);

    fireEvent.keyDown(document.body, { key: 'Escape' });
    vi.advanceTimersByTime(0);
    fixture.detectChanges();
    expect(screen.queryByRole('tooltip')).toBeNull();
    expect(onBodyKey).not.toHaveBeenCalled();

    fireEvent.keyDown(document.body, { key: 'Escape' });
    expect(onBodyKey).toHaveBeenCalledTimes(1);
    document.body.removeEventListener('keydown', onBodyKey);
  });
});

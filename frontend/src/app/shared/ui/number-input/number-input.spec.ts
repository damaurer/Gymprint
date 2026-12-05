import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { NumberInput, parseNumberInput } from './number-input';

describe('NumberInput', () => {
  async function setup(value = 62.5) {
    const changes: number[] = [];
    const result = await render(NumberInput, {
      inputs: { label: 'Gewicht', unit: 'kg', value, step: 2.5, min: 0, max: 100 },
      providers: [provideTestTranslations()],
    });
    result.fixture.componentInstance.value.subscribe((next) => changes.push(next));
    return { ...result, changes, field: screen.getByRole('spinbutton', { name: 'Gewicht' }) };
  }

  it('announces value and unit as a spinbutton', async () => {
    const { field } = await setup();
    expect(field.getAttribute('aria-valuenow')).toBe('62.5');
    expect(field.getAttribute('aria-valuetext')).toBe('62,5 kg');
    expect(field.getAttribute('inputmode')).toBe('decimal');
  });

  it('steps with the plus and minus buttons', async () => {
    const { changes } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Gewicht um 2,5 kg erhöhen' }));
    expect(changes).toEqual([65]);
  });

  it('uses arrows for one step and page keys for five', async () => {
    const { field, changes, fixture } = await setup();
    fireEvent.keyDown(field, { key: 'ArrowDown' });
    fixture.componentRef.setInput('value', 60);
    fireEvent.keyDown(field, { key: 'PageUp' });
    expect(changes).toEqual([60, 72.5]);
  });

  it('jumps to the limits with Home and End', async () => {
    const { field, changes } = await setup();
    fireEvent.keyDown(field, { key: 'End' });
    fireEvent.keyDown(field, { key: 'Home' });
    expect(changes).toEqual([100, 0]);
  });

  it('accepts typed numbers with comma or point and clamps them', async () => {
    const { field, changes } = await setup();
    fireEvent.input(field, { target: { value: '61,25' } });
    fireEvent.blur(field);
    fireEvent.input(field, { target: { value: '150.5' } });
    fireEvent.keyDown(field, { key: 'Enter' });
    fireEvent.input(field, { target: { value: 'abc' } });
    fireEvent.blur(field);
    expect(changes).toEqual([61.25, 100]);
  });

  it('steps with the mouse wheel only while focused with a fine pointer', async () => {
    const { field, changes } = await setup();
    const matchMedia = vi.fn().mockReturnValue({ matches: true });
    vi.stubGlobal('matchMedia', matchMedia);
    fireEvent.wheel(field, { deltaY: -100 });
    field.focus();
    fireEvent.wheel(field, { deltaY: -100 });
    vi.unstubAllGlobals();
    expect(changes).toEqual([65]);
  });

  it('repeats while a step button is held', async () => {
    vi.useFakeTimers();
    try {
      const { changes } = await setup(10);
      const plus = screen.getByRole('button', { name: 'Gewicht um 2,5 kg erhöhen' });
      fireEvent.pointerDown(plus, { button: 0 });
      vi.advanceTimersByTime(450 + 3 * 90);
      fireEvent.pointerUp(plus);
      fireEvent.click(plus);
      expect(changes).toEqual([12.5, 15, 17.5]);
    } finally {
      vi.useRealTimers();
    }
  });

  it('marks the step at the limit as unavailable and keeps the focus there', async () => {
    const { changes } = await setup(97.5);
    const plus = screen.getByRole('button', { name: 'Gewicht um 2,5 kg erhöhen' });
    plus.focus();
    fireEvent.click(plus);
    expect(plus.getAttribute('aria-disabled')).toBe('true');
    expect(document.activeElement).toBe(plus);
    fireEvent.click(plus);
    expect(changes).toEqual([100]);
  });

  it('stops repeating at the limit even without pointerup', async () => {
    vi.useFakeTimers();
    try {
      const { changes, fixture } = await setup(95);
      fireEvent.pointerDown(screen.getByRole('button', { name: 'Gewicht um 2,5 kg erhöhen' }), {
        button: 0,
      });
      vi.advanceTimersByTime(450 + 10 * 90);
      fixture.componentRef.setInput('value', 50);
      vi.advanceTimersByTime(10 * 90);
      expect(changes).toEqual([97.5, 100]);
    } finally {
      vi.useRealTimers();
    }
  });

  it('has no accessibility violations', async () => {
    const { container } = await setup();
    await expectNoA11yViolations(container);
  });

  it('shows and takes durations as minutes and seconds', async () => {
    const changes: number[] = [];
    const result = await render(NumberInput, {
      inputs: { label: 'Pause', unit: 'Pause', value: 90, step: 15, format: 'duration' },
      providers: [provideTestTranslations()],
    });
    result.fixture.componentInstance.value.subscribe((next) => changes.push(next));
    const field = screen.getByRole('spinbutton', { name: 'Pause' }) as HTMLInputElement;
    expect(field.value).toBe('1:30');
    expect(field.getAttribute('aria-valuetext')).toBe('1:30 Pause');
    fireEvent.click(screen.getByRole('button', { name: 'Pause um 15 s erhöhen' }));
    expect(changes).toEqual([105]);
    fireEvent.input(field, { target: { value: '2:15' } });
    fireEvent.blur(field);
    expect(changes).toEqual([105, 135]);
  });

  it('keeps the label for screen readers in the compact layout', async () => {
    const { container } = await render(NumberInput, {
      inputs: { label: 'Satz 1: Gewicht', unit: 'kg', value: 60, step: 2.5, compact: true },
      providers: [provideTestTranslations()],
    });
    expect(screen.getByRole('spinbutton', { name: 'Satz 1: Gewicht' })).toBeTruthy();
    expect(container.querySelector('label')?.classList).toContain('gp-sr-only');
    expect(container.querySelector('.row.compact')).toBeTruthy();
    await expectNoA11yViolations(container);
  });
});

describe('parseNumberInput', () => {
  it('reads decimals with comma or point and durations with colons', () => {
    expect(parseNumberInput('62,5')).toBe(62.5);
    expect(parseNumberInput(' 1 000 ')).toBe(1000);
    expect(parseNumberInput('')).toBeNull();
    expect(parseNumberInput('abc')).toBeNull();
    expect(parseNumberInput('1:30', 'duration')).toBe(90);
    expect(parseNumberInput('1:02:00', 'duration')).toBe(3720);
    expect(parseNumberInput('45', 'duration')).toBe(45);
    expect(parseNumberInput('1:x', 'duration')).toBeNull();
  });
});

import { fireEvent, render, screen } from '@testing-library/angular';
import { signal } from '@angular/core';

import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { Segmented } from './segmented';
import { Switch } from './switch';
import { TabPanel, Tabs } from './tabs';
import { IsoWeekday, Weekdays } from './weekdays';

const providers = [provideTestTranslations()];

describe('Switch', () => {
  it('toggles and shows its state as text', async () => {
    const value = signal(false);
    const { container, fixture } = await render(
      `<gp-switch label="Erinnerungen" [(value)]="value" />`,
      { imports: [Switch], componentProperties: { value }, providers },
    );
    const control = screen.getByRole('switch', { name: /Erinnerungen/ }) as HTMLInputElement;
    expect(control.checked).toBe(false);
    expect(container.textContent).toContain('Aus');
    fireEvent.click(control);
    fixture.detectChanges();
    expect(value()).toBe(true);
    expect(container.textContent).toContain('An');
    await expectNoA11yViolations(container);
  });
});

describe('Segmented', () => {
  it('works as a radio group with arrow keys', async () => {
    const value = signal<string | null>('kg');
    const { container, fixture } = await render(
      `<gp-segmented label="Einheit" [options]="options" [(value)]="value" />`,
      {
        imports: [Segmented],
        componentProperties: {
          value,
          options: [
            { value: 'kg', label: 'kg' },
            { value: 'lb', label: 'lb' },
            { value: 'st', label: 'st' },
          ],
        },
        providers,
      },
    );
    const group = screen.getByRole('radiogroup', { name: 'Einheit' });
    const kg = screen.getByRole('radio', { name: 'kg' });
    expect(kg.getAttribute('aria-checked')).toBe('true');
    expect(kg.tabIndex).toBe(0);
    expect(screen.getByRole('radio', { name: 'lb' }).tabIndex).toBe(-1);

    const press = (key: string) => {
      fireEvent.keyDown(screen.getByRole('radio', { checked: true }), { key });
      fixture.detectChanges();
      return value();
    };
    expect(group).toBeTruthy();
    expect(press('ArrowRight')).toBe('lb');
    expect(press('End')).toBe('st');
    expect(press('ArrowRight')).toBe('kg');
    expect(press('ArrowLeft')).toBe('st');
    fixture.detectChanges();
    await expectNoA11yViolations(container);
  });
});

describe('Weekdays', () => {
  it('toggles ISO weekdays with full names', async () => {
    const value = signal<readonly IsoWeekday[]>([1, 5]);
    const { container } = await render(`<gp-weekdays label="Trainingstage" [(value)]="value" />`, {
      imports: [Weekdays],
      componentProperties: { value },
      providers,
    });
    expect(screen.getByRole('group', { name: 'Trainingstage' })).toBeTruthy();
    const monday = screen.getByRole('button', { name: 'Montag' });
    expect(monday.getAttribute('aria-pressed')).toBe('true');
    expect(monday.textContent?.trim()).toBe('Mo');
    fireEvent.click(screen.getByRole('button', { name: 'Mittwoch' }));
    expect(value()).toEqual([1, 3, 5]);
    fireEvent.click(monday);
    expect(value()).toEqual([3, 5]);
    await expectNoA11yViolations(container);
  });
});

describe('Tabs', () => {
  it('switches panels with arrow keys and keeps one tab stop', async () => {
    const selected = signal('week');
    const { container, fixture } = await render(
      `<gp-tabs label="Zeitraum" [tabs]="tabs" [(selected)]="selected">
         <p gpTabPanel="week">Wochenwerte</p>
         <p gpTabPanel="month">Monatswerte</p>
       </gp-tabs>`,
      {
        imports: [Tabs, TabPanel],
        componentProperties: {
          selected,
          tabs: [
            { id: 'week', label: 'Woche' },
            { id: 'month', label: 'Monat' },
          ],
        },
        providers,
      },
    );
    const list = screen.getByRole('tablist', { name: 'Zeitraum' });
    expect(screen.getByRole('tabpanel', { name: 'Woche' }).textContent).toBe('Wochenwerte');
    expect(list).toBeTruthy();
    fireEvent.keyDown(screen.getByRole('tab', { name: 'Woche' }), { key: 'ArrowRight' });
    fixture.detectChanges();
    expect(selected()).toBe('month');
    const month = screen.getByRole('tab', { name: 'Monat' });
    expect(month.getAttribute('aria-selected')).toBe('true');
    expect(month.tabIndex).toBe(0);
    expect(screen.getByRole('tab', { name: 'Woche' }).tabIndex).toBe(-1);
    expect(screen.getByRole('tabpanel', { name: 'Monat' }).textContent).toBe('Monatswerte');
    expect(screen.queryByRole('tabpanel', { name: 'Woche' })).toBeNull();
    await expectNoA11yViolations(container);
  });
});

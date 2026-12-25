import { Component, signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RestDrawer } from './rest-drawer';

@Component({
  imports: [RestDrawer],
  template: `
    <gp-rest-drawer [startedAt]="startedAt()" [remaining]="remaining()">
      <p data-testid="inside">Ring</p>
    </gp-rest-drawer>
  `,
})
class Host {
  readonly startedAt = signal('2026-12-24T09:00:00.000Z');
  readonly remaining = signal(83_000);
}

async function setup() {
  const result = await render(Host, { providers: [provideTestTranslations()] });
  const drawer = () => screen.getByTestId('rest-drawer');
  return { ...result, drawer };
}

function swipe(target: Element, dy: number) {
  fireEvent.pointerDown(target, { pointerId: 1, clientY: 300, button: 0, pointerType: 'touch' });
  fireEvent.pointerMove(target, { pointerId: 1, clientY: 300 + dy / 2, pointerType: 'touch' });
  fireEvent.pointerMove(target, { pointerId: 1, clientY: 300 + dy, pointerType: 'touch' });
  fireEvent.pointerUp(target, { pointerId: 1, clientY: 300 + dy, pointerType: 'touch' });
}

describe('RestDrawer', () => {
  it('beginnt offen und schiebt sich per Wischen nach unten zur Leiste mit der Zeit', async () => {
    const { container, fixture, drawer } = await setup();
    expect(screen.getByTestId('inside')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Pause zur Leiste zuklappen' })).toBeTruthy();
    await expectNoA11yViolations(container);

    swipe(drawer(), 80);
    fixture.detectChanges();
    expect(screen.queryByTestId('inside')).toBeNull();
    expect(screen.getByTestId('rest-bar-countdown').textContent?.trim()).toBe('1:23');
    const open = screen.getByRole('button', { name: /Pause 1:23 aufklappen/ });
    expect(open.getAttribute('aria-expanded')).toBe('false');
    await expectNoA11yViolations(container);

    swipe(drawer(), -80);
    fixture.detectChanges();
    expect(screen.getByTestId('inside')).toBeTruthy();
  });

  it('kurzes Ziehen ändert nichts, der Klick danach zählt nicht als Tippen', async () => {
    const { fixture, drawer } = await setup();
    swipe(drawer(), 20);
    fireEvent.click(screen.getByTestId('rest-toggle'));
    fixture.detectChanges();
    expect(screen.getByTestId('inside')).toBeTruthy();
  });

  it('Tippen oder Tastatur am Griff klappt auf und zu', async () => {
    const { fixture } = await setup();
    fireEvent.click(screen.getByTestId('rest-toggle'));
    fixture.detectChanges();
    expect(screen.queryByTestId('inside')).toBeNull();
    fireEvent.click(screen.getByTestId('rest-toggle'));
    fixture.detectChanges();
    expect(screen.getByTestId('inside')).toBeTruthy();
  });

  it('öffnet sich bei einer neuen Pause wieder', async () => {
    const { fixture } = await setup();
    fireEvent.click(screen.getByTestId('rest-toggle'));
    fixture.detectChanges();
    expect(screen.queryByTestId('inside')).toBeNull();
    fixture.componentInstance.startedAt.set('2026-12-24T09:05:00.000Z');
    fixture.detectChanges();
    expect(screen.getByTestId('inside')).toBeTruthy();
  });
});

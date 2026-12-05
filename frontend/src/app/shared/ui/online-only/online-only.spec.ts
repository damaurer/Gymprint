import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../../core/offline/connectivity.service';
import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { OnlineOnly } from './online-only';

@Component({
  imports: [OnlineOnly],
  template: `
    <button type="button" gpOnlineOnly="coach.offline.reason" (click)="clicks = clicks + 1">
      Fragen
    </button>
    <button type="button" gpOnlineOnly>Teilen</button>
  `,
})
class Host {
  clicks = 0;
}

describe('gpOnlineOnly', () => {
  it('disables the button offline and names the reason', async () => {
    const { container, fixture } = await render(Host, { providers: [provideTestTranslations()] });
    const ask = screen.getByRole('button', { name: 'Fragen' });
    fireEvent.click(ask);
    expect(fixture.componentInstance.clicks).toBe(1);
    expect(ask.hasAttribute('disabled')).toBe(false);

    TestBed.inject(ConnectivityService).markUnreachable();
    fixture.detectChanges();

    expect(ask.hasAttribute('disabled')).toBe(true);
    expect(
      screen.getByRole('button', {
        name: 'Fragen',
        description: 'Der KI-Trainer geht nur online.',
      }),
    ).toBe(ask);
    expect(
      screen.getByRole('button', { name: 'Teilen', description: 'Nur online verfügbar.' }),
    ).toBeTruthy();
    await expectNoA11yViolations(container);

    TestBed.inject(ConnectivityService).markReachable();
    fixture.detectChanges();
    expect(ask.hasAttribute('disabled')).toBe(false);
    expect(ask.getAttribute('aria-describedby')).toBeNull();
    expect(screen.queryByText('Der KI-Trainer geht nur online.')).toBeNull();
  });

  it('keeps the own aria-disabled binding of a button', async () => {
    @Component({
      imports: [OnlineOnly],
      template: `<button type="button" gpOnlineOnly [attr.aria-disabled]="'true'">
        Zurückholen
      </button>`,
    })
    class Locked {}
    await render(Locked, { providers: [provideTestTranslations()] });
    expect(screen.getByRole('button', { name: 'Zurückholen' }).getAttribute('aria-disabled')).toBe(
      'true',
    );
  });
});

import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { CoachService } from '../../core/coach/coach.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AskCoach } from './ask-coach';

async function setup(aiEnabled = true) {
  const coach = { send: vi.fn(async () => true) };
  const asked = vi.fn();
  const view = await render(AskCoach, {
    inputs: { query: 'Jefferson Curl' },
    on: { asked },
    providers: [
      provideRouter([]),
      provideTestTranslations(),
      { provide: CoachService, useValue: coach },
      { provide: SettingsService, useValue: { aiEnabled: signal(aiEnabled) } },
    ],
  });
  return { ...view, coach, asked };
}

describe('AskCoach (#102)', () => {
  it('sends the searched name to the coach and opens the chat', async () => {
    const { container, coach, asked } = await setup();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Trainer fragen' }));
    await vi.waitFor(() => expect(coach.send).toHaveBeenCalled());
    expect(coach.send).toHaveBeenCalledWith(expect.stringContaining('„Jefferson Curl“'));
    expect(navigate).toHaveBeenCalledWith('/coach');
    expect(asked).toHaveBeenCalled();
    await expectNoA11yViolations(container);
  });

  it('is locked with a reason offline and when the coach is off', async () => {
    const { fixture } = await setup();
    TestBed.inject(ConnectivityService).markUnreachable();
    fixture.detectChanges();
    const button = screen.getByRole('button', { name: 'Trainer fragen' }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(button.getAttribute('aria-describedby')).toBeTruthy();
    expect(screen.getByText('Den Trainer fragen geht nur mit Verbindung.')).toBeTruthy();
  });

  it('names the settings when the coach is switched off', async () => {
    await setup(false);
    expect(
      (screen.getByRole('button', { name: 'Trainer fragen' }) as HTMLButtonElement).disabled,
    ).toBe(true);
    expect(screen.getByText(/Schalte den KI-Trainer in den Einstellungen ein/)).toBeTruthy();
  });
});

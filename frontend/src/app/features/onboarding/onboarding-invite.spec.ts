import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ProfileService } from '../../core/profile/profile.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ProposalRequestFlow } from '../program/proposal-flow';
import { OnboardingInvite, inviteToOnboarding } from './onboarding-invite';

const COMPLETE = {
  mainGoal: 'hypertrophy',
  experience: 'beginner',
  daysPerWeek: 3,
  sessionMinutes: 60,
};

async function setup(profile: object | null, level: 2 | 3 = 3) {
  const start = vi.fn().mockResolvedValue(true);
  const view = await render(
    `<gp-onboarding-invite [highlight]="true" [level]="level">
       <a gpInviteAlt href="/plans/new">Plan selbst erstellen</a>
     </gp-onboarding-invite>`,
    {
      imports: [OnboardingInvite],
      componentProperties: { level },
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: ProfileService, useValue: { profile: signal(profile) } },
        { provide: ProposalRequestFlow, useValue: { start } },
      ],
    },
  );
  return { view, start };
}

describe('inviteToOnboarding', () => {
  it('invites only with the AI coach on, without a program and without a running proposal', () => {
    expect(inviteToOnboarding(true, null, null)).toBe(true);
    expect(inviteToOnboarding(false, null, null)).toBe(false);
    // Programm noch nicht geladen (undefined) oder vorhanden
    expect(inviteToOnboarding(true, undefined, null)).toBe(false);
    expect(inviteToOnboarding(true, { id: 'p' }, null)).toBe(false);
    expect(inviteToOnboarding(true, null, { status: 'generating' })).toBe(false);
  });
});

describe('OnboardingInvite', () => {
  it('leads to the questionnaire and the form while the profile is incomplete', async () => {
    const { view } = await setup(null);
    expect(
      screen.getByRole('heading', { level: 3, name: 'Lass dir deinen Plan erstellen' }),
    ).toBeTruthy();
    expect(screen.getAllByRole('listitem')).toHaveLength(3);
    expect(screen.getByRole('link', { name: 'Fragebogen starten' }).getAttribute('href')).toBe(
      '/onboarding',
    );
    expect(screen.getByRole('link', { name: 'Lieber als Formular' }).getAttribute('href')).toBe(
      '/onboarding/form',
    );
    expect(screen.getByRole('link', { name: 'Plan selbst erstellen' })).toBeTruthy();
    expect(screen.getByTestId('onboarding-invite').classList).toContain('gp-ring');
    await expectNoA11yViolations(view.container);
  });

  it('requests the program directly once the questionnaire is answered', async () => {
    const { start } = await setup(COMPLETE, 2);
    expect(screen.getByRole('heading', { level: 2 })).toBeTruthy();
    expect(screen.queryByRole('link', { name: 'Fragebogen starten' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Programm erstellen lassen' }));
    expect(start).toHaveBeenCalledWith('initial');
  });
});

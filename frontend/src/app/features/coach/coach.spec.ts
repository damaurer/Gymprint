import { TestBed } from '@angular/core/testing';
import { ActivatedRoute } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { of } from 'rxjs';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Coach } from './coach';

describe('Coach', () => {
  it('explains offline that the coach needs a connection', async () => {
    const { container, fixture } = await render(Coach, {
      providers: [
        provideTestTranslations(),
        { provide: ActivatedRoute, useValue: { data: of({ title: 'shell.ai.name', icon: 'ai' }) } },
      ],
    });
    expect(screen.queryByText('Der KI-Trainer braucht eine Verbindung')).toBeNull();

    TestBed.inject(ConnectivityService).markUnreachable();
    fixture.detectChanges();

    expect(
      await screen.findByRole('heading', { name: 'Der KI-Trainer braucht eine Verbindung' }),
    ).toBeTruthy();
    await expectNoA11yViolations(container);
  });
});

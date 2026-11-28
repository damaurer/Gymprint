import { signal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, type ParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { RivalFeedEntry } from '../../core/rivals/rival-events';
import { RivalService } from '../../core/rivals/rival.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalFeed } from './feed';

describe('RivalFeed', () => {
  const entries: RivalFeedEntry[] = [
    {
      id: 'e2',
      kind: 'record',
      sender: 'Sam',
      text: 'neue Bestleistung: Bankdrücken, 85,0 kg × 5',
      occurredAt: new Date().toISOString(),
      late: false,
    },
    {
      id: 'e1',
      kind: 'started',
      sender: 'Sam',
      text: 'hat um 07:30 trainiert',
      occurredAt: new Date(Date.now() - 3_600_000).toISOString(),
      late: true,
    },
  ];

  async function setup(
    options: {
      offline?: boolean;
      entries?: RivalFeedEntry[];
      fail?: boolean;
      params?: BehaviorSubject<ParamMap>;
    } = {},
  ) {
    const rivals = {
      events: vi.fn(() =>
        options.fail
          ? Promise.reject(new Error('down'))
          : Promise.resolve(options.entries ?? entries),
      ),
    };
    const view = await render(RivalFeed, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: RivalService, useValue: rivals },
        ...(options.params
          ? [{ provide: ActivatedRoute, useValue: { queryParamMap: options.params } }]
          : []),
        {
          provide: ConnectivityService,
          useValue: { offline: signal(!!options.offline), online: signal(!options.offline) },
        },
      ],
    });
    return { view, rivals };
  }

  it('zeigt die Mitteilungen der Kontrahenten mit fertigem Text', async () => {
    const { view, rivals } = await setup();
    expect(await screen.findByText(/neue Bestleistung: Bankdrücken/)).toBeTruthy();
    expect(screen.getByText(/hat um 07:30 trainiert/)).toBeTruthy();
    expect(screen.getByText(/nachgemeldet/)).toBeTruthy();
    expect(rivals.events).toHaveBeenCalledWith('de');
    expect(
      screen.getByRole('heading', { level: 2, name: 'Neues von deinen Kontrahenten' }),
    ).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('erklärt die leere Liste', async () => {
    await setup({ entries: [] });
    expect(await screen.findByText('Noch nichts Neues')).toBeTruthy();
  });

  it('lädt offline nichts und sagt es', async () => {
    const { rivals } = await setup({ offline: true });
    expect(screen.getByText('Gerade offline')).toBeTruthy();
    expect(rivals.events).not.toHaveBeenCalled();
  });

  it('meldet einen Fehler beim Laden', async () => {
    await setup({ fail: true });
    expect(await screen.findByRole('alert')).toBeTruthy();
  });

  it('hebt die angetippte Mitteilung hervor und lädt bei einem weiteren Push neu', async () => {
    const params = new BehaviorSubject(convertToParamMap({ event: 'e1' }));
    const { view, rivals } = await setup({ params });
    await screen.findByText(/hat um 07:30 trainiert/);
    expect(view.container.querySelector('[aria-current="true"]')?.textContent).toContain(
      'hat um 07:30 trainiert',
    );
    expect(rivals.events).toHaveBeenCalledTimes(1);
    params.next(convertToParamMap({ event: 'e2' }));
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    expect(rivals.events).toHaveBeenCalledTimes(2);
    expect(view.container.querySelector('[aria-current="true"]')?.textContent).toContain(
      'neue Bestleistung',
    );
  });
});

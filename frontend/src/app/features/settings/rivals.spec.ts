import { signal } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { type RivalProfile, type RivalStatus, rivalStatus } from '../../core/rivals/rival';
import { RivalService } from '../../core/rivals/rival.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { RivalSettings } from './rivals';

function stored(patch: Partial<RivalProfile> = {}): RivalProfile {
  return {
    id: 'p1',
    active: true,
    shareValues: true,
    hideDetails: false,
    quietFrom: '22:00',
    quietTo: '07:00',
    consentVersion: 1,
    consentedAt: '2026-11-28T12:00:00Z',
    excludedAt: null,
    ...patch,
  };
}

describe('RivalSettings', () => {
  async function setup(
    options: { profile?: RivalProfile | null; choice?: string; offline?: boolean } = {},
  ) {
    const profile = signal<RivalProfile | null>(
      options.profile === undefined ? stored() : options.profile,
    );
    const status = signal<RivalStatus>(rivalStatus(profile()));
    const rivals = {
      profile,
      status,
      overview: vi.fn(() => Promise.resolve({ status: 'active', rivals: 23, blocked: 2 })),
      update: vi.fn((patch: Partial<RivalProfile>) => {
        profile.update((p) => (p ? { ...p, ...patch } : p));
        status.set(rivalStatus(profile()));
        return Promise.resolve();
      }),
      revoke: vi.fn(() => {
        profile.update((p) => (p ? { ...p, consentVersion: null, active: false } : p));
        status.set(rivalStatus(profile()));
        return Promise.resolve();
      }),
    };
    const sheets = { open: vi.fn(() => ({ result: Promise.resolve(options.choice) })) };
    const toasts = { show: vi.fn() };
    const view = await render(RivalSettings, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: RivalService, useValue: rivals },
        { provide: SheetService, useValue: sheets },
        { provide: ToastService, useValue: toasts },
        {
          provide: ConnectivityService,
          useValue: { offline: signal(options.offline ?? false), online: signal(!options.offline) },
        },
      ],
    });
    const router = view.fixture.debugElement.injector.get(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    return { rivals, sheets, toasts, view, navigate };
  }

  it('shows the artboard rows with counts and pauses when switched off', async () => {
    const { rivals, toasts, view } = await setup();
    expect(await screen.findByText('23')).toBeTruthy();
    expect(screen.getByText('Blockierte Personen')).toBeTruthy();
    expect(screen.getByRole('switch', { name: /Ruhezeiten/ })).toBeTruthy();
    expect((screen.getByTestId('rival-settings-quiet-from') as HTMLInputElement).value).toBe(
      '22:00',
    );
    await expectNoA11yViolations(view.container);

    fireEvent.click(screen.getByRole('switch', { name: /Kontrahenten-Modus/ }));
    await vi.waitFor(() => expect(rivals.update).toHaveBeenCalledWith({ active: false }));
    expect(toasts.show).toHaveBeenCalledWith(expect.stringContaining('Pausiert'));
    // Pausiert bleiben Einstellungen und Wege erhalten
    expect(screen.getByText('Alle Kontrahenten')).toBeTruthy();
  });

  it('changes values, details and quiet hours through the queue', async () => {
    const { rivals } = await setup();
    fireEvent.click(screen.getByRole('switch', { name: /Details verbergen/ }));
    expect(rivals.update).toHaveBeenCalledWith({ hideDetails: true });
    fireEvent.click(screen.getByRole('switch', { name: /Werte bei Bestleistungen/ }));
    expect(rivals.update).toHaveBeenCalledWith({ shareValues: false });
    const to = screen.getByTestId('rival-settings-quiet-to') as HTMLInputElement;
    to.value = '06:30';
    fireEvent.change(to);
    expect(rivals.update).toHaveBeenCalledWith({ quietTo: '06:30' });
    fireEvent.click(screen.getByRole('switch', { name: /Ruhezeiten/ }));
    expect(rivals.update).toHaveBeenCalledWith({ quietFrom: null, quietTo: null });
  });

  it('turns on only through the consent without a valid consent', async () => {
    const { rivals, navigate, view } = await setup({ profile: null });
    expect(screen.getByText(/Beim Einschalten zeigt dir Gymprint zuerst/)).toBeTruthy();
    expect(screen.queryByText('Einwilligung widerrufen')).toBeNull();
    fireEvent.click(screen.getByRole('switch', { name: /Kontrahenten-Modus/ }));
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith('/rivals/consent'));
    expect(rivals.update).not.toHaveBeenCalled();
    await expectNoA11yViolations(view.container);
  });

  it('lets the mode rest with a new consent version and links to it', async () => {
    await setup({ profile: stored({ consentVersion: 0 }) });
    expect(screen.getByText(/Der Modus ruht, bis du der neuen Fassung zustimmst/)).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Neue Fassung ansehen' }).getAttribute('href')).toBe(
      '/rivals/consent',
    );
    expect(screen.queryByText('Details verbergen')).toBeNull();
  });

  it('names the consequences and revokes only after confirmation', async () => {
    const { rivals, sheets, toasts } = await setup({ choice: 'revoke' });
    await screen.findByText('23');
    fireEvent.click(screen.getByRole('button', { name: /Einwilligung widerrufen/ }));
    await vi.waitFor(() => expect(rivals.revoke).toHaveBeenCalled());
    expect(sheets.open).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({ data: { connections: 23 } }),
    );
    expect(toasts.show).toHaveBeenCalledWith(expect.stringContaining('Einwilligung widerrufen'));
  });

  it('only pauses when chosen in the sheet', async () => {
    const { rivals } = await setup({ choice: 'pause' });
    fireEvent.click(screen.getByRole('button', { name: /Einwilligung widerrufen/ }));
    await vi.waitFor(() => expect(rivals.update).toHaveBeenCalledWith({ active: false }));
    expect(rivals.revoke).not.toHaveBeenCalled();
  });

  it('needs a connection to revoke', async () => {
    await setup({ offline: true });
    expect(
      (screen.getByRole('button', { name: /Einwilligung widerrufen/ }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });

  it('still lets an excluded person revoke the consent', async () => {
    const { rivals } = await setup({
      profile: stored({ excludedAt: '2026-11-28T13:00:00Z' }),
      choice: 'revoke',
    });
    expect(screen.getByTestId('rival-settings-excluded')).toBeTruthy();
    expect(screen.queryByTestId('rival-settings-mode')).toBeNull();
    fireEvent.click(screen.getByTestId('rival-settings-revoke'));
    await vi.waitFor(() => expect(rivals.revoke).toHaveBeenCalled());
  });
});

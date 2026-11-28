import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, waitFor } from '@testing-library/angular';

import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { VoicePackage } from '../../core/voice/voice-package';
import { VoicePackageService, VoicePackageState } from '../../core/voice/voice-package.service';
import { VoiceRecognitionService } from '../../core/voice/voice-recognition.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { VoiceSettings } from './voice';

const PACKAGE = {
  version: 'v1',
  files: [{ url: '/a', size: 57_000_000, sha256: 'x' }],
} as unknown as VoicePackage;

function fakePackages(state: VoicePackageState, installed: VoicePackage | null = null) {
  const current = signal<VoicePackageState>(state);
  const remote = signal<VoicePackage | null>(PACKAGE);
  const fake = {
    state: current,
    progress: signal<{ loaded: number; total: number } | null>(null),
    remote,
    installed: signal(installed),
    size: computed(() => (remote() ? 57_000_000 : null)),
    updateAvailable: signal(false),
    knowsConnectionType: false,
    refresh: vi.fn(async () => undefined),
    download: vi.fn(async () => current.set('downloading')),
    pause: vi.fn(() => current.set('paused')),
    remove: vi.fn(async () => current.set('absent')),
  };
  return fake;
}

describe('VoiceSettings (FA-VOICE-06a, FA-VOICE-09)', () => {
  beforeEach(() => localStorage.clear());

  async function setup(packages: ReturnType<typeof fakePackages>, answer = true) {
    const confirm = vi.fn<(options: object) => Promise<boolean>>(async () => answer);
    const view = await render(VoiceSettings, {
      providers: [
        provideTestTranslations(),
        { provide: VoicePackageService, useValue: packages },
        { provide: VoiceRecognitionService, useValue: { supported: true, stop: vi.fn() } },
        { provide: ConfirmService, useValue: { confirm } },
      ],
    });
    return { ...view, confirm, device: TestBed.inject(DeviceSettingsService) };
  }

  it('asks with the size before the first download and stays off without consent', async () => {
    const packages = fakePackages('absent');
    const { confirm, device, container } = await setup(packages, false);
    expect(screen.getByTestId('voice-model-status').textContent).toContain('Nicht geladen · 57 MB');

    fireEvent.click(screen.getByRole('switch', { name: /Sprachbefehle/ }));
    await waitFor(() => expect(confirm).toHaveBeenCalled());
    expect(confirm.mock.calls[0][0]).toMatchObject({ title: 'Sprachmodell laden?' });
    expect(JSON.stringify(confirm.mock.calls[0][0])).toContain('57 MB');
    expect(JSON.stringify(confirm.mock.calls[0][0])).toContain('nur im WLAN');
    await waitFor(() => expect(device.voiceEnabled()).toBe(false));
    expect(packages.download).not.toHaveBeenCalled();
    expect(
      (screen.getByRole('switch', { name: /Sprachbefehle/ }) as HTMLInputElement).checked,
    ).toBe(false);
    await expectNoA11yViolations(container);
  });

  it('switches on and downloads after consent, then pauses, resumes and deletes', async () => {
    const packages = fakePackages('absent');
    const { confirm, device, fixture } = await setup(packages, true);

    fireEvent.click(screen.getByRole('switch', { name: /Sprachbefehle/ }));
    await waitFor(() => expect(packages.download).toHaveBeenCalled());
    expect(device.voiceEnabled()).toBe(true);
    packages.progress.set({ loaded: 12_000_000, total: 57_000_000 });
    fixture.detectChanges();
    expect(screen.getByTestId('voice-model-status').textContent).toContain(
      'Wird geladen · 12 von 57 MB',
    );
    expect(screen.getByRole('progressbar', { name: 'Download des Sprachmodells' })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Pausieren' }));
    expect(packages.pause).toHaveBeenCalled();
    fixture.detectChanges();
    expect(screen.getByTestId('voice-model-status').textContent).toContain(
      'Pausiert · 12 von 57 MB',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Fortsetzen' }));
    expect(packages.download).toHaveBeenCalledTimes(2);

    packages.state.set('ready');
    packages.installed.set(PACKAGE);
    fixture.detectChanges();
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    await waitFor(() => expect(packages.remove).toHaveBeenCalled());
    expect(confirm).toHaveBeenLastCalledWith(expect.objectContaining({ danger: true }));
    expect(device.voiceEnabled()).toBe(false);
  });

  it('switches on without asking when the model is already on the device', async () => {
    const packages = fakePackages('ready', PACKAGE);
    const { confirm, device } = await setup(packages);
    expect(screen.getByTestId('voice-model-status').textContent).toContain('Geladen · 57 MB');
    fireEvent.click(screen.getByRole('switch', { name: /Sprachbefehle/ }));
    expect(device.voiceEnabled()).toBe(true);
    expect(confirm).not.toHaveBeenCalled();
    // „Zuhören im Training“ ist an, sobald Sprachbefehle an sind
    expect(
      (screen.getByRole('switch', { name: /Zuhören im Training/ }) as HTMLInputElement).disabled,
    ).toBe(false);
  });

  it('explains a missing model on the server, unknown connection types and slow devices', async () => {
    const packages = fakePackages('unavailable');
    localStorage.setItem('gp.device', JSON.stringify({ voiceTooSlow: true }));
    const { fixture } = await setup(packages);
    expect(
      (screen.getByRole('switch', { name: /Sprachbefehle/ }) as HTMLInputElement).disabled,
    ).toBe(true);
    expect(screen.getByText('Dieser Server stellt kein Sprachmodell bereit.')).toBeTruthy();
    expect(screen.getByText(/meldet die Verbindungsart nicht/)).toBeTruthy();
    packages.installed.set(PACKAGE);
    fixture.detectChanges();
    expect(screen.getByTestId('voice-slow').textContent).toContain('zu langsam');
  });

  it('switches each announcement and the command language on this device (#113, FA-VOICE-07)', async () => {
    const { device, container, fixture } = await setup(fakePackages('ready', PACKAGE));
    expect(device.announceConfirm()).toBe(true);
    fireEvent.click(screen.getByRole('switch', { name: /Pausenende ansagen/ }));
    fireEvent.click(screen.getByRole('switch', { name: /Nächsten Satz ansagen/ }));
    fireEvent.click(screen.getByRole('switch', { name: /Bestätigungen ansagen/ }));
    expect(device.announceRest()).toBe(true);
    expect(device.announceNext()).toBe(true);
    expect(device.announceConfirm()).toBe(false);
    expect(screen.getByTestId('settings-voice-language').textContent).toContain('Wie die App');
    device.voiceLanguage.set('en');
    fixture.detectChanges();
    expect(screen.getByTestId('settings-voice-language').textContent).toContain('Englisch');
    await expectNoA11yViolations(container);
  });
});

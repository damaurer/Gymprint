import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { ConnectivityService } from '../offline/connectivity.service';
import { DeviceSettingsService } from '../settings/device-settings.service';
import { VoicePackageService } from './voice-package.service';

/** Leere Ablage; der Server stellt kein Modell bereit. */
function emptyCaches() {
  return {
    open: async () => ({ match: async () => undefined }),
    delete: vi.fn(async () => true),
  };
}

describe('VoicePackageService (#73)', () => {
  beforeEach(() => {
    vi.stubGlobal('caches', emptyCaches());
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(null, { status: 404 })),
    );
    TestBed.configureTestingModule({
      providers: [
        {
          provide: DeviceSettingsService,
          useValue: { voiceWifiOnly: signal(true), voiceTooSlow: signal(true) },
        },
        { provide: ConnectivityService, useValue: { online: signal(true) } },
      ],
    });
  });

  afterEach(() => vi.unstubAllGlobals());

  it('forgets "too slow" when the package is deleted, so a new download measures again', async () => {
    const packages = TestBed.inject(VoicePackageService);
    const device = TestBed.inject(DeviceSettingsService);
    await packages.remove();
    expect(device.voiceTooSlow()).toBe(false);
    expect(packages.installed()).toBeNull();
  });
});

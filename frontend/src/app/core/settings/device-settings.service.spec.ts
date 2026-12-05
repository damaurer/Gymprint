import { TestBed } from '@angular/core/testing';

import { DeviceSettingsService } from './device-settings.service';

describe('DeviceSettingsService', () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => TestBed.resetTestingModule());

  it('keeps vibration on this device only and vibrates only when switched on', () => {
    const vibrate = vi.fn();
    Object.defineProperty(navigator, 'vibrate', { value: vibrate, configurable: true });
    const device = TestBed.inject(DeviceSettingsService);
    expect(device.vibration()).toBe(true);

    device.vibrate(50);
    expect(vibrate).toHaveBeenCalledWith(50);

    device.vibration.set(false);
    TestBed.tick();
    device.vibrate(50);
    expect(vibrate).toHaveBeenCalledTimes(1);
    expect(JSON.parse(localStorage.getItem('gp.device') ?? '{}')).toEqual({
      vibration: false,
      restSound: true,
      notificationsAsked: false,
      voiceEnabled: false,
      voiceListen: true,
      voiceWifiOnly: true,
      voiceTooSlow: false,
      gymQuestions: true,
      coachPanel: false,
    });
  });

  it('starts from the stored choice', () => {
    localStorage.setItem('gp.device', JSON.stringify({ vibration: false }));
    expect(TestBed.inject(DeviceSettingsService).vibration()).toBe(false);
  });
});

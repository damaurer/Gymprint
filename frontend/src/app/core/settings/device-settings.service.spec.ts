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
      announceRest: false,
      announceNext: false,
      announceConfirm: true,
      voiceLanguage: 'auto',
      gymQuestions: true,
      coachPanel: false,
      readAnswers: false,
      micExplained: false,
    });
  });

  it('starts from the stored choice', () => {
    localStorage.setItem('gp.device', JSON.stringify({ vibration: false }));
    expect(TestBed.inject(DeviceSettingsService).vibration()).toBe(false);
  });

  it('keeps only known command languages', () => {
    localStorage.setItem('gp.device', JSON.stringify({ voiceLanguage: 'fr', announceRest: true }));
    const device = TestBed.inject(DeviceSettingsService);
    expect(device.voiceLanguage()).toBe('auto');
    expect(device.announceRest()).toBe(true);
  });
});

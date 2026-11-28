import { signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { VoiceInterpreterService } from '../../core/voice/voice-interpreter.service';
import { VoicePackageService } from '../../core/voice/voice-package.service';
import { VoiceRecognitionService } from '../../core/voice/voice-recognition.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { provideTestTranslations } from '../../../testing/translations';
import { VoiceControl } from './voice-control';

function fakeVoice() {
  const mode = signal<'listen' | 'record' | null>(null);
  const mic = signal<'off' | 'listening' | 'recording'>('off');
  return {
    supported: true,
    engine: signal('ready'),
    mic,
    mode,
    speaking: signal(false),
    paused: signal(false),
    lastText: signal<{ text: string } | null>(null),
    available: signal(true),
    ensureEngine: vi.fn().mockResolvedValue(true),
    listen: vi.fn(() => {
      mode.set('listen');
      mic.set('listening');
    }),
    record: vi.fn(() => {
      mode.set('record');
      mic.set('recording');
    }),
    stop: vi.fn(() => {
      mode.set(null);
      mic.set('off');
    }),
  };
}

async function setup() {
  const voice = fakeVoice();
  const result = await render(VoiceControl, {
    inputs: { exerciseNames: ['Kniebeuge'], active: true },
    providers: [
      provideTestTranslations(),
      { provide: VoiceRecognitionService, useValue: voice },
      { provide: VoicePackageService, useValue: { installed: signal({ version: 'v1' }) } },
      {
        provide: DeviceSettingsService,
        useValue: {
          voiceListen: signal(false),
          voiceTooSlow: signal(false),
          voiceLanguage: signal('auto'),
        },
      },
      { provide: ConnectivityService, useValue: { offline: signal(false) } },
      { provide: VoiceInterpreterService, useValue: { basicOnly: signal(false) } },
      { provide: SheetService, useValue: { open: vi.fn() } },
    ],
  });
  return { ...result, voice };
}

describe('VoiceControl (#73)', () => {
  it('releases a running push-to-talk recording when the workout ends', async () => {
    const { fixture, voice } = await setup();
    fireEvent.click(screen.getByTestId('voice-mic'));
    expect(voice.record).toHaveBeenCalled();
    fixture.componentRef.setInput('active', false);
    fixture.detectChanges();
    expect(voice.stop).toHaveBeenCalled();
    expect(voice.mode()).toBeNull();
  });

  it('does not carry the recognized text over to the next workout', async () => {
    const { fixture, voice } = await setup();
    voice.lastText.set({ text: 'Satz fertig' });
    fixture.destroy();
    expect(voice.lastText()).toBeNull();
  });
});

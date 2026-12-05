import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { DeviceSettingsService } from '../settings/device-settings.service';
import { speakableText, speechParts } from './read-aloud';
import { ReadAloudService } from './read-aloud.service';
import { VoiceMuteService } from './voice-mute.service';
import { VoiceRecognitionService } from './voice-recognition.service';

describe('speakableText (#114)', () => {
  it('liest Markdown ohne Zeichen, Links nur mit Text und ohne Codeblöcke', () => {
    const text = speakableText(
      [
        '## Dein Plan',
        '',
        'Mach **drei Sätze** _Kniebeugen_ und schau in [deinen Plan](/plans/p1).',
        '',
        '- Montag: Beine',
        '- Mittwoch: `Push`',
        '',
        '```',
        'const x = 1;',
        '```',
        '',
        '| Übung | Sätze |',
        '| --- | --- |',
        '| Klimmzüge | 3 |',
      ].join('\n'),
    );
    expect(text).toBe(
      'Dein Plan. Mach drei Sätze Kniebeugen und schau in deinen Plan. Montag: Beine. Mittwoch: Push. Übung, Sätze. Klimmzüge, 3.',
    );
    expect(text).not.toMatch(/[*_#`|[\]]/);
  });

  it('teilt lange Texte an Satzgrenzen', () => {
    const sentence = 'Das ist ein Satz mit einigen Wörtern darin. ';
    const parts = speechParts(sentence.repeat(10).trim());
    expect(parts.length).toBeGreaterThan(1);
    expect(parts.every((part) => part.length <= 200)).toBe(true);
    expect(parts.join(' ')).toBe(sentence.repeat(10).trim());
  });
});

describe('ReadAloudService (#114)', () => {
  const spoken: { text: string; lang: string; onend: (() => void) | null }[] = [];
  const cancel = vi.fn();
  const mode = signal<'listen' | 'record' | 'dictate' | null>(null);

  class FakeUtterance {
    lang = '';
    onend: (() => void) | null = null;
    onerror: (() => void) | null = null;
    constructor(readonly text: string) {}
  }

  beforeEach(() => {
    spoken.length = 0;
    cancel.mockClear();
    mode.set(null);
    vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance);
    vi.stubGlobal('speechSynthesis', {
      speak: (utterance: FakeUtterance) => spoken.push(utterance),
      cancel,
    });
    TestBed.configureTestingModule({
      providers: [
        {
          provide: DeviceSettingsService,
          useValue: { readAnswers: signal(false) },
        },
        { provide: VoiceRecognitionService, useValue: { mode } },
      ],
    });
  });

  afterEach(() => vi.unstubAllGlobals());

  it('liest nur eingeschaltet, stoppt bei neuer Eingabe und hebt die Stummschaltung auf', () => {
    const service = TestBed.inject(ReadAloudService);
    const mute = TestBed.inject(VoiceMuteService);
    service.read('**Hallo**', 'de');
    expect(spoken).toHaveLength(0);

    service.toggle();
    service.read('**Hallo** du.', 'de');
    expect(spoken.map((u) => [u.text, u.lang])).toEqual([['Hallo du.', 'de-DE']]);
    expect(service.reading()).toBe(true);
    expect(mute.muted()!.ms).toBeGreaterThan(0);

    service.stop();
    expect(cancel).toHaveBeenCalled();
    expect(service.reading()).toBe(false);
    expect(mute.muted()).toEqual({ ms: 0 });

    service.read('Noch einmal.', 'en');
    expect(spoken.at(-1)?.lang).toBe('en-US');
    spoken.at(-1)!.onend?.();
    expect(service.reading()).toBe(false);
  });

  it('liest während einer Spracheingabe nicht vor', () => {
    const service = TestBed.inject(ReadAloudService);
    const mute = TestBed.inject(VoiceMuteService);
    service.toggle();
    mode.set('dictate');
    service.read('Fertige Antwort.', 'de');
    expect(spoken).toHaveLength(0);
    expect(service.reading()).toBe(false);
    expect(mute.muted()).toBeNull();

    mode.set('listen');
    service.read('Fertige Antwort.', 'de');
    expect(spoken).toHaveLength(1);
  });
});

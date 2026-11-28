import { Provider, signal } from '@angular/core';
import { Subject } from 'rxjs';

import type { VoicePackageState } from '../app/core/voice/voice-package.service';
import { VoicePackageService } from '../app/core/voice/voice-package.service';
import {
  VoiceContext,
  VoiceEngineState,
  VoiceMicState,
  VoiceRecognitionService,
  VoiceText,
} from '../app/core/voice/voice-recognition.service';

/**
 * Simulierter Transkriber für Komponententests der Spracheingabe (#114): statt Mikrofon und Worker merkt er sich die
 * Aufnahme und liefert auf `say` einen erkannten Text wie der Worker nach dem Stopp. `buffered` zeigt, ob gerade
 * „Ton“ im Speicher liegt: nur zwischen `dictate` und dem Ergebnis.
 */
export function fakeVoice(options: { installed?: boolean; state?: VoicePackageState } = {}) {
  const texts = new Subject<VoiceText>();
  const mode = signal<'listen' | 'record' | 'dictate' | null>(null);
  const mic = signal<VoiceMicState>('off');
  const recognition = {
    supported: true,
    engine: signal<VoiceEngineState>('ready'),
    mic,
    mode,
    level: signal(0),
    texts: texts.asObservable(),
    buffered: false,
    contexts: [] as VoiceContext[],
    dictate: (context: VoiceContext) => {
      recognition.contexts.push(context);
      recognition.buffered = true;
      mode.set('dictate');
      mic.set('recording');
    },
    endDictation: () => {
      mode.set(null);
      mic.set('off');
    },
    /** Ergebnis der Umwandlung; danach liegt nichts mehr im Speicher. */
    say: (text: string) => {
      recognition.buffered = false;
      texts.next({ text, source: 'dictate', ms: 100 });
    },
  };
  const installed = options.installed ?? true;
  const packages = {
    state: signal<VoicePackageState>(options.state ?? (installed ? 'ready' : 'absent')),
    installed: signal(installed ? { version: 'test' } : null),
    remote: signal({ version: 'test' }),
    size: signal(40_000_000),
    progress: signal(null),
    refresh: vi.fn(async () => undefined),
    download: vi.fn(async () => undefined),
  };
  const providers: Provider[] = [
    { provide: VoiceRecognitionService, useValue: recognition },
    { provide: VoicePackageService, useValue: packages },
  ];
  return { recognition, packages, providers };
}

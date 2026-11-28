/**
 * Nachrichten zwischen App und Sprach-Worker (#73, ADR 0046). Der Worker (`src/voice/voice-worker.ts`) wird mit
 * `tools/voice-build.mjs` gebaut und mit dem Sprachpaket geladen; beide Seiten nutzen diese Typen.
 */

/** Sprachen der Erkennung; gleich den Sprachen der Oberfläche. */
export type VoiceLanguage = 'de' | 'en';

export interface VoiceLoadRequest {
  readonly type: 'load';
  /** Ordner der Modelle ab Wurzel, z. B. `/voice/models/`. */
  readonly modelPath: string;
  /** Modell-ID unter `modelPath`, z. B. `onnx-community/whisper-tiny`. */
  readonly whisper: string;
  readonly whisperDtype: string;
  /** Silero VAD unter `modelPath`, z. B. `onnx-community/silero-vad`. */
  readonly vad: string;
  /** ONNX Runtime Web (WASM) ab Wurzel. */
  readonly ortWasm: string;
  readonly ortMjs: string;
}

/** Ein Stück Mikrofon-Ton, schon 16 kHz mono (vom AudioWorklet über einen eigenen Port). */
export interface VoiceAudioMessage {
  readonly type: 'audio';
  readonly samples: Float32Array;
}

export type VoiceWorkerRequest =
  | VoiceLoadRequest
  /** Zuhören: Sprechabschnitte über die Sprachaktivitätserkennung erkennen. */
  | { readonly type: 'listen'; readonly language: VoiceLanguage; readonly prompt: string }
  /** Sprechtaste: alles bis `stop` als ein Abschnitt. */
  | { readonly type: 'record'; readonly language: VoiceLanguage; readonly prompt: string }
  /** Zuhören bzw. Aufnahme beenden; eine laufende Sprechtaste wird noch erkannt. */
  | { readonly type: 'stop' }
  /** Eigene Töne und Ansagen: so lange nicht auswerten (in ms ab Empfang). */
  | { readonly type: 'mute'; readonly ms: number }
  /** Ein Abschnitt direkt (Tests, Messung). */
  | {
      readonly type: 'transcribe';
      readonly id: number;
      readonly samples: Float32Array;
      readonly language: VoiceLanguage;
      readonly prompt: string;
    }
  /** Den Port des AudioWorklets übernehmen. */
  | { readonly type: 'port'; readonly port: MessagePort };

export type VoiceWorkerEvent =
  /** Modelle geladen; `benchmarkMs` = Erkennung von 2 s Ton (Maß für „Gerät zu langsam“). */
  | { readonly type: 'ready'; readonly loadMs: number; readonly benchmarkMs: number }
  /** Sprachaktivität beginnt oder endet (für die Anzeige „hört zu“). */
  | { readonly type: 'speech'; readonly active: boolean }
  /** Erkannter Text eines Abschnitts; `ms` vom Ende des Abschnitts bis zum Text. */
  | { readonly type: 'text'; readonly id?: number; readonly text: string; readonly ms: number }
  | { readonly type: 'error'; readonly id?: number; readonly message: string };

/** Anfangskontext für Whisper (docs/02 §4.3a): Befehlswörter, Einheiten, Zahlen, Übungen des Plans. */
export function voicePrompt(language: VoiceLanguage, exerciseNames: readonly string[]): string {
  const base =
    language === 'de'
      ? 'Satz fertig. 8 Wiederholungen, 82,5 Kilo. Pause, nächste Übung, überspringen, rückgängig. Start, Stopp, Runde fertig.'
      : 'Set done. 8 reps, 82.5 kilos. Rest, next exercise, skip, undo. Start, stop, round done.';
  let prompt = base;
  for (const name of exerciseNames) {
    // Whisper nimmt höchstens 224 Kontext-Token; rund 400 Zeichen bleiben sicher darunter
    if (prompt.length + name.length + 2 > 400) break;
    prompt += ` ${name}.`;
  }
  return prompt;
}

/** Ab dieser Zeit für 2 s Ton gilt das Gerät als zu langsam für Sprachbefehle (Ziel: Text unter 1 s). */
export const TOO_SLOW_BENCHMARK_MS = 3000;

/**
 * Höchstzahl erzeugter Token für ein Stück Ton (Prüfung #74): Whisper erfindet auf Rauschen sonst bis zu 448 Token
 * Text, was die Messung der Geschwindigkeit verfälscht („zu langsam“) und die Erkennung minutenlang blockieren kann.
 * Gesprochen werden höchstens rund 5 Token je Sekunde; 8 je Sekunde und ein Sockel von 16 lassen Luft.
 */
export function maxTextTokens(samples: number): number {
  return Math.min(448, 16 + Math.ceil((samples / 16_000) * 8));
}

/** „Sprache der Befehle“ dieses Geräts (#113): fest gewählt oder wie die Oberfläche. */
export function commandLanguage(setting: 'auto' | 'de' | 'en', uiLanguage: string): VoiceLanguage {
  if (setting !== 'auto') return setting;
  return uiLanguage === 'en' ? 'en' : 'de';
}

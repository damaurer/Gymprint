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
  /**
   * Sprechtaste bzw. Spracheingabe (#114): alles bis `stop` als eine Aufnahme, höchstens `maxSeconds` (Standard 15 s;
   * die Spracheingabe in Chat und Erstgespräch 60 s). Längere Aufnahmen erkennt der Worker in Stücken.
   */
  | {
      readonly type: 'record';
      readonly language: VoiceLanguage;
      readonly prompt: string;
      readonly maxSeconds?: number;
    }
  /** Zuhören bzw. Aufnahme beenden; eine laufende Sprechtaste wird noch erkannt. */
  | { readonly type: 'stop' }
  /** Eigene Töne und Ansagen: so lange nicht auswerten (in ms ab Empfang); 0 hebt das sofort auf. */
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
  /**
   * Erkannter Text eines Abschnitts; `ms` vom Ende des Abschnitts bis zum Text. `record`: Text einer beendeten
   * Aufnahme (Sprechtaste, Spracheingabe), auch wenn inzwischen wieder zugehört wird.
   */
  | {
      readonly type: 'text';
      readonly id?: number;
      readonly text: string;
      readonly ms: number;
      readonly record?: boolean;
    }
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

/** Höchstdauer der Sprechtaste im Training (#73). */
export const RECORD_MAX_SECONDS = 15;
/** Höchstdauer der Spracheingabe in Chat und Erstgespräch (#114, Benutzerhandbuch 7.1). */
export const DICTATION_MAX_SECONDS = 60;
/** Whisper verarbeitet höchstens 30 s am Stück; längere Aufnahmen gehen in Stücken dieser Länge (#114). */
export const TRANSCRIBE_CHUNK_SECONDS = 28;

/** Teilt eine Aufnahme in Stücke für Whisper (#114); kurze Aufnahmen bleiben ein Stück. */
export function transcribeChunks(samples: Float32Array, sampleRate = 16_000): Float32Array[] {
  const size = TRANSCRIBE_CHUNK_SECONDS * sampleRate;
  const chunks: Float32Array[] = [];
  let start = 0;
  // Ein Rest unter einer halben Sekunde ist meist Stille oder ein abgeschnittenes Wort: er bleibt am vorigen Stück
  while (samples.length - start > size + sampleRate / 2) {
    chunks.push(samples.subarray(start, start + size));
    start += size;
  }
  chunks.push(samples.subarray(start));
  return chunks;
}

/**
 * Anfangskontext der Spracheingabe in Chat und Erstgespräch (#114, docs/02 §4.3a): Begriffe aus Zielen,
 * Muskelgruppen, Equipment und Wochentagen, im Chat zusätzlich Übungen der eigenen Pläne. Höchstens rund 400 Zeichen
 * (Whisper nimmt 224 Kontext-Token).
 */
export function dictationPrompt(language: VoiceLanguage, terms: readonly string[]): string {
  const base =
    language === 'de'
      ? 'Muskelaufbau, Kraft, Abnehmen, Ausdauer, Beweglichkeit. Brust, Rücken, Schulter, Beine, Bizeps, Trizeps, Bauch. Langhantel, Kurzhantel, Kabelzug, Maschine, Kettlebell. Montag, Dienstag, Mittwoch, Donnerstag, Freitag, Samstag, Sonntag. Dreimal die Woche, eine Stunde.'
      : 'Muscle gain, strength, weight loss, endurance, mobility. Chest, back, shoulder, legs, biceps, triceps, abs. Barbell, dumbbell, cable, machine, kettlebell. Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday. Three times a week, one hour.';
  let prompt = base;
  for (const term of terms) {
    if (!term || prompt.includes(term)) continue;
    if (prompt.length + term.length + 2 > 400) break;
    prompt += ` ${term}.`;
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

import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, InjectionToken, computed, inject, signal } from '@angular/core';
import { firstValueFrom, timeout } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import { SettingsService } from '../settings/settings.service';
import type { SkipReason } from '../workout/workout';
import type {
  SpokenKind,
  SpokenUnit,
  SpokenValue,
  VoiceIntent,
  VoiceQuestion,
} from './voice-command';
import type { VoiceLanguage } from './voice-protocol';

/** Zeitbudget der Auswertung durch das Sprachmodell (docs/02 §4.3a Stufe 4, TNFA-00). */
export const VOICE_INTERPRET_TIMEOUT = new InjectionToken<number>('VOICE_INTERPRET_TIMEOUT', {
  providedIn: 'root',
  factory: () => 1_500,
});

/** Darunter fragt die App nach, statt auszuführen (FA-VOICE-04). */
export const VOICE_MIN_CONFIDENCE = 0.6;

/** So lange bleibt es nach „Trainer aus“ oder „nicht eingerichtet“ bei den Grundbefehlen, ohne neu zu fragen. */
const UNAVAILABLE_PAUSE_MS = 5 * 60_000;
/** Gründe, aus denen der Server auf absehbare Zeit nichts auswertet. */
const LASTING_REASONS = new Set([
  'user_disabled',
  'globally_disabled',
  'not_configured',
  'provider_blocked',
]);

/** Zusammenhang aus dem Training, wie er angezeigt wird; Werte je Feld des Satzes. */
export interface InterpretContext {
  readonly text: string;
  readonly language: VoiceLanguage;
  readonly exerciseId?: string;
  readonly trackingType?: string;
  readonly setNumber?: number;
  readonly setCount?: number;
  readonly side?: 'left' | 'right';
  readonly target?: Readonly<Record<string, number>>;
  readonly shown?: Readonly<Record<string, number>>;
  readonly last?: Readonly<Record<string, number>>;
  readonly unit?: 'kg' | 'lbs';
  readonly equipmentNames?: readonly string[];
  readonly resting?: boolean;
  readonly restSeconds?: number;
  readonly expectsAnswer?: boolean;
}

/** Antwort des Servers (`VoiceInterpretation`). */
export interface InterpretationDto {
  readonly intent: string;
  readonly values: readonly {
    readonly value: number;
    readonly kind: string | null;
    readonly unit: string | null;
  }[];
  readonly seconds: number | null;
  readonly reason: string | null;
  readonly question: string | null;
  readonly side: string | null;
  readonly name: string | null;
  readonly setting: string | null;
  readonly planned: boolean;
  readonly confidence: number;
}

/** Was das Modell verstanden hat; `confident: false` heißt nachfragen. */
export type Interpretation =
  | { readonly kind: 'intent'; readonly intent: VoiceIntent; readonly confident: boolean }
  | { readonly kind: 'coach'; readonly confident: boolean }
  | { readonly kind: 'none' };

/**
 * Befehlsauswertung durch das Sprachmodell (#113, docs/02 §4.3a Stufe 3, ADR 0086): schickt den Text, der den
 * Vorfilter passiert hat, mit dem Zusammenhang an `POST /api/voice/interpret`. `null` heißt Grundbefehle: offline,
 * Trainer aus, Modell nicht eingerichtet, Fehler oder keine Antwort innerhalb von 1,5 Sekunden (die verspätete Antwort
 * wird verworfen). Bei ausgeschaltetem Trainer verlässt kein Text das Gerät. Audio geht nie hinaus.
 */
@Injectable({ providedIn: 'root' })
export class VoiceInterpreterService {
  private readonly http = inject(HttpClient);
  private readonly connectivity = inject(ConnectivityService);
  private readonly settings = inject(SettingsService);
  private readonly budget = inject(VOICE_INTERPRET_TIMEOUT);

  /** Server wertet gerade nicht aus (Trainer aus, nicht eingerichtet); bis `blockedUntil` nicht fragen. */
  private readonly blocked = signal(false);
  private blockedUntil = 0;
  /** Die letzte Auswertung kam zu spät oder ging schief; bis zur nächsten erfolgreichen „Nur Grundbefehle“. */
  private readonly failed = signal(false);

  /** Hinweis „Nur Grundbefehle“ an der Mikrofonfläche. */
  readonly basicOnly = computed(
    () =>
      !this.connectivity.online() || !this.settings.aiEnabled() || this.blocked() || this.failed(),
  );

  /** Mit dem Modell auswerten ist gerade möglich; sonst gleich die Grundbefehle, ohne zu fragen. */
  available(): boolean {
    if (this.blocked() && Date.now() >= this.blockedUntil) this.blocked.set(false);
    return this.connectivity.online() && this.settings.aiEnabled() && !this.blocked();
  }

  async interpret(context: InterpretContext): Promise<Interpretation | null> {
    if (!this.available()) return null;
    try {
      const dto = await firstValueFrom(
        this.http
          .post<InterpretationDto>('/api/voice/interpret', body(context))
          .pipe(timeout(this.budget)),
      );
      this.failed.set(false);
      return toInterpretation(dto);
    } catch (error) {
      if (
        error instanceof HttpErrorResponse &&
        error.status === 503 &&
        LASTING_REASONS.has(String((error.error as { reason?: unknown } | null)?.reason))
      ) {
        this.blockedUntil = Date.now() + UNAVAILABLE_PAUSE_MS;
        this.blocked.set(true);
      }
      this.failed.set(!(error instanceof HttpErrorResponse && error.status === 429));
      return null;
    }
  }
}

/** Nur gesetzte Angaben, damit der Server keine leeren Felder prüfen muss. */
function body(context: InterpretContext): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(context).filter(
      ([, value]) =>
        value !== undefined &&
        value !== null &&
        !(Array.isArray(value) && value.length === 0) &&
        !(typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === 0),
    ),
  );
}

const KINDS: readonly SpokenKind[] = ['weight', 'reps', 'time', 'distance', 'level', 'rounds'];
const UNITS: readonly SpokenUnit[] = ['kg', 'lbs', 's', 'min', 'm', 'km'];
const QUESTIONS: readonly VoiceQuestion[] = ['remaining', 'next', 'lastTime'];
const REASONS: readonly SkipReason[] = [
  'equipment_busy',
  'equipment_broken',
  'equipment_missing',
  'pain',
  'no_time',
  'no_motivation',
  'other',
];
const SIMPLE = new Set([
  'lastTime',
  'skipRest',
  'next',
  'previous',
  'replace',
  'addSet',
  'undo',
  'start',
  'stop',
  'round',
  'end',
  'yes',
  'no',
]);

/** Antwort des Servers als Absicht der Grundbefehle; was nicht passt, gilt als „kein Befehl“. */
export function toInterpretation(dto: InterpretationDto): Interpretation {
  const confident = typeof dto.confidence === 'number' && dto.confidence >= VOICE_MIN_CONFIDENCE;
  if (dto.intent === 'coach') return { kind: 'coach', confident };
  const intent = toIntent(dto);
  return intent ? { kind: 'intent', intent, confident } : { kind: 'none' };
}

function toIntent(dto: InterpretationDto): VoiceIntent | null {
  const values = (dto.values ?? []).flatMap((entry): SpokenValue[] =>
    typeof entry?.value === 'number' && Number.isFinite(entry.value)
      ? [
          {
            value: entry.value,
            ...(KINDS.includes(entry.kind as SpokenKind) ? { kind: entry.kind as SpokenKind } : {}),
            ...(UNITS.includes(entry.unit as SpokenUnit) ? { unit: entry.unit as SpokenUnit } : {}),
          },
        ]
      : [],
  );
  switch (dto.intent) {
    case 'complete':
      return dto.planned
        ? { type: 'complete', values, planned: true }
        : { type: 'complete', values };
    case 'set':
    case 'delta':
    case 'correct':
      return values.length > 0 ? { type: dto.intent, values } : null;
    case 'extendRest':
      return dto.seconds && dto.seconds > 0 ? { type: 'extendRest', seconds: dto.seconds } : null;
    case 'skip':
      return {
        type: 'skip',
        reason: REASONS.includes(dto.reason as SkipReason) ? (dto.reason as SkipReason) : 'other',
      };
    case 'ask':
      return QUESTIONS.includes(dto.question as VoiceQuestion)
        ? { type: 'ask', question: dto.question as VoiceQuestion }
        : null;
    case 'side':
      return (dto.side === 'left' || dto.side === 'right') && values.length > 0
        ? { type: 'side', side: dto.side, values }
        : null;
    case 'equipment':
      return dto.name && dto.setting
        ? { type: 'equipment', name: dto.name, value: dto.setting }
        : null;
    default:
      return SIMPLE.has(dto.intent) ? ({ type: dto.intent } as VoiceIntent) : null;
  }
}

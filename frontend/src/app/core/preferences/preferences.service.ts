import { DOCUMENT, Injectable, effect, inject, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { Language, detectLanguage } from '../i18n/i18n.config';
import { asLanguage } from '../i18n/locale.service';
import { WeightUnit } from '../format/weight';

export type ThemeChoice = 'system' | 'light' | 'dark';
/** ISO-Wochentag 1 (Montag) bis 7 (Sonntag). */
export type WeekStart = 1 | 2 | 3 | 4 | 5 | 6 | 7;

/** Wochenbeginn Montag (E-39). */
export const DEFAULT_WEEK_START: WeekStart = 1;

export interface Preferences {
  readonly language: Language;
  readonly weightUnit: WeightUnit;
  readonly theme: ThemeChoice;
  /** Bewegung und Lichteffekte anhalten, auch wenn das System sie erlaubt. */
  readonly reduceMotion: boolean;
  readonly weekStart: WeekStart;
}

const STORAGE_KEY = 'gp.preferences';

/**
 * Darstellung (FA-SET-01 bis 03): Sprache, Gewichtseinheit, Design, Bewegung und Wochenbeginn. Wirkt
 * sofort und ohne Neuladen. Gilt auf allen Geräten über die Einstellungen im Konto (#51,
 * `SettingsService` setzt sie über `applySynced`); der Browser merkt sich den letzten Stand nur, damit
 * die App vor dem Öffnen der lokalen Datenbank (und vor der Anmeldung) schon richtig aussieht.
 *
 * - Sprache: `lang` an <html>, ngx-translate und alle Intl-Formate folgen.
 * - Design: `data-theme` an <html> (ohne Attribut gilt die Systemeinstellung, tokens.scss),
 *   `theme-color` folgt der Grundfarbe.
 * - Bewegung: `data-motion="reduce"` an <html> hält Animationen an wie die Systemeinstellung.
 */
@Injectable({ providedIn: 'root' })
export class PreferencesService {
  private readonly document = inject(DOCUMENT);
  private readonly translate = inject(TranslateService);
  private readonly stored = readStored(this.document.defaultView);

  readonly language = signal<Language>(
    this.stored.language ?? detectLanguage(this.document.defaultView?.navigator.language),
  );
  readonly weightUnit = signal<WeightUnit>(this.stored.weightUnit ?? 'kg');
  readonly theme = signal<ThemeChoice>(this.stored.theme ?? 'system');
  readonly reduceMotion = signal(this.stored.reduceMotion ?? false);
  readonly weekStart = signal<WeekStart>(this.stored.weekStart ?? DEFAULT_WEEK_START);

  constructor() {
    // Sprache sofort setzen, nicht erst mit dem ersten Effektlauf: Sonst laden Bereichsrouten beim
    // Direkteinstieg zuerst ohne aktuelle Sprache, und die Oberfläche blinkt kurz auf Deutsch auf.
    this.document.documentElement.lang = this.language();
    this.translate.use(this.language());

    effect(() => {
      const language = this.language();
      this.document.documentElement.lang = language;
      this.translate.use(language);
      rememberLanguageForServer(this.document, language);
    });
    rememberZoneForServer(this.document);

    effect(() => {
      const theme = this.theme();
      const root = this.document.documentElement;
      if (theme === 'system') root.removeAttribute('data-theme');
      else root.setAttribute('data-theme', theme);
      this.syncThemeColor(theme);
    });

    effect(() => {
      const root = this.document.documentElement;
      if (this.reduceMotion()) root.setAttribute('data-motion', 'reduce');
      else root.removeAttribute('data-motion');
    });

    effect(() => this.persist());
  }

  /**
   * Stand aus den Einstellungen im Konto (#51). Nicht gewählte Felder (`null`) lassen den Wert dieses
   * Geräts stehen, z. B. Systemsprache und Systemdesign beim ersten Start.
   */
  applySynced(values: { readonly [K in keyof Preferences]?: Preferences[K] | null }): void {
    if (values.language) this.language.set(asLanguage(values.language));
    if (values.weightUnit === 'kg' || values.weightUnit === 'lb')
      this.weightUnit.set(values.weightUnit);
    if (values.theme && isTheme(values.theme)) this.theme.set(values.theme);
    if (typeof values.reduceMotion === 'boolean') this.reduceMotion.set(values.reduceMotion);
    if (values.weekStart && isWeekStart(values.weekStart)) this.weekStart.set(values.weekStart);
  }

  /** Startwert aus dem Konto (#42, #51); eine Wahl auf diesem Gerät hat bis dahin Vorrang. */
  applyDefaults(defaults: Partial<Preferences>): void {
    if (!this.stored.language && defaults.language)
      this.language.set(asLanguage(defaults.language));
    if (!this.stored.weightUnit && defaults.weightUnit) this.weightUnit.set(defaults.weightUnit);
    if (!this.stored.theme && defaults.theme) this.theme.set(defaults.theme);
  }

  private syncThemeColor(theme: ThemeChoice): void {
    const metas = [...this.document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]')];
    if (theme === 'system') {
      // Ursprüngliche Werte je Medienabfrage aus index.html wiederherstellen
      metas.forEach((meta) => {
        if (meta.dataset['original']) meta.content = meta.dataset['original'];
      });
      return;
    }
    const ground = this.document.defaultView
      ?.getComputedStyle(this.document.documentElement)
      .getPropertyValue('--gp-color-ground')
      .trim();
    if (!ground) return;
    metas.forEach((meta) => {
      meta.dataset['original'] ??= meta.content;
      meta.content = ground;
    });
  }

  private persist(): void {
    const value: Preferences = {
      language: this.language(),
      weightUnit: this.weightUnit(),
      theme: this.theme(),
      reduceMotion: this.reduceMotion(),
      weekStart: this.weekStart(),
    };
    try {
      this.document.defaultView?.localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
    } catch {
      // Speicher gesperrt (privates Fenster): die Wahl gilt dann nur für diese Sitzung.
    }
  }
}

function readStored(window: Window | null): Partial<Preferences> {
  try {
    const raw = window?.localStorage.getItem(STORAGE_KEY);
    const parsed = raw ? (JSON.parse(raw) as Partial<Preferences>) : {};
    return {
      language: parsed.language ? asLanguage(parsed.language) : undefined,
      weightUnit:
        parsed.weightUnit === 'lb' || parsed.weightUnit === 'kg' ? parsed.weightUnit : undefined,
      theme: parsed.theme && isTheme(parsed.theme) ? parsed.theme : undefined,
      reduceMotion: typeof parsed.reduceMotion === 'boolean' ? parsed.reduceMotion : undefined,
      weekStart: parsed.weekStart && isWeekStart(parsed.weekStart) ? parsed.weekStart : undefined,
    };
  } catch {
    return {};
  }
}

function isTheme(value: string): value is ThemeChoice {
  return value === 'system' || value === 'light' || value === 'dark';
}

function isWeekStart(value: number): value is WeekStart {
  return Number.isInteger(value) && value >= 1 && value <= 7;
}

/** Cookie mit der Sprache dieses Geräts; der Server lädt damit die passenden Übersetzungen vorab (#278, ADR 0114). */
export const LANGUAGE_COOKIE = 'gymprint-lang';

function rememberLanguageForServer(document: Document, language: Language): void {
  setServerHint(document, LANGUAGE_COOKIE, language);
}

/** Cookie mit der Zeitzone des Geräts, damit `RoutePreloads` die Daten der Startseite vorlädt (#280). */
export const ZONE_COOKIE = 'gymprint-zone';

/** Zeitzone des Geräts wie `deviceZone()` der Startseite (dort nicht importiert, sonst wüchse `main.js`). */
function rememberZoneForServer(document: Document): void {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  if (/^[\w+/-]{1,64}$/.test(zone)) setServerHint(document, ZONE_COOKIE, zone);
}

/**
 * Hinweis für den Server zum Vorabladen (ADR 0114): ein Jahr, `SameSite=Lax`, ohne Personenbezug; `null` löscht ihn.
 * Ohne Cookies lädt der Server nur weniger vorab.
 */
export function setServerHint(document: Document, name: string, value: string | null): void {
  const secure = document.location?.protocol === 'https:' ? '; Secure' : '';
  const age = value === null ? 0 : 31536000;
  try {
    document.cookie = `${name}=${value ?? ''}; Path=/; Max-Age=${age}; SameSite=Lax${secure}`;
  } catch {
    // Cookies gesperrt: nichts vorab
  }
}

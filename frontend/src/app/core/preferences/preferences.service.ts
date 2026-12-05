import { DOCUMENT, Injectable, effect, inject, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { Language, detectLanguage } from '../i18n/i18n.config';
import { asLanguage } from '../i18n/locale.service';
import { WeightUnit } from '../format/weight';

export type ThemeChoice = 'system' | 'light' | 'dark';

export interface Preferences {
  readonly language: Language;
  readonly weightUnit: WeightUnit;
  readonly theme: ThemeChoice;
}

const STORAGE_KEY = 'gp.preferences';

/**
 * Darstellung (FA-SET-01 bis 03): Sprache, Gewichtseinheit und Design. Wirkt sofort und ohne
 * Neuladen; gespeichert vorerst nur im Browser, ab #51 zusätzlich im Konto.
 *
 * - Sprache: `lang` an <html>, ngx-translate und alle Intl-Formate folgen.
 * - Design: `data-theme` an <html> (ohne Attribut gilt die Systemeinstellung, tokens.scss),
 *   `theme-color` folgt der Grundfarbe. Bewegung folgt immer der Systemeinstellung.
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

  constructor() {
    // Sprache sofort setzen, nicht erst mit dem ersten Effektlauf: Sonst laden Bereichsrouten beim
    // Direkteinstieg zuerst ohne aktuelle Sprache, und die Oberfläche blinkt kurz auf Deutsch auf.
    this.document.documentElement.lang = this.language();
    this.translate.use(this.language());

    effect(() => {
      const language = this.language();
      this.document.documentElement.lang = language;
      this.translate.use(language);
    });

    effect(() => {
      const theme = this.theme();
      const root = this.document.documentElement;
      if (theme === 'system') root.removeAttribute('data-theme');
      else root.setAttribute('data-theme', theme);
      this.syncThemeColor(theme);
    });

    effect(() => this.persist());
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
      theme: ['system', 'light', 'dark'].includes(parsed.theme ?? '') ? parsed.theme : undefined,
    };
  } catch {
    return {};
  }
}

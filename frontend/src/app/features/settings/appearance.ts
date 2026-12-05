import { ChangeDetectionStrategy, Component, Injector, computed, inject } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { WeightUnit } from '../../core/format/weight';
import { LANGUAGES, Language } from '../../core/i18n/i18n.config';
import {
  PreferencesService,
  ThemeChoice,
  WeekStart,
} from '../../core/preferences/preferences.service';
import { SettingsService } from '../../core/settings/settings.service';
import { openShortcutHelp } from '../../core/shortcuts/help-shortcut';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Switch } from '../../shared/ui/form/switch';
import { ChoiceOption, ChoiceRow } from './choice';

/** Tage, mit denen eine Woche beginnen kann (E-39): Montag, Samstag, Sonntag. */
const WEEK_STARTS: readonly WeekStart[] = [1, 6, 7];

/**
 * App und Daten › Darstellung (docs/04 §5.12, FA-SET-01 bis 03, E-39): Design, Bewegung, Gewichtseinheit,
 * Sprache und Wochenbeginn. Wirkt sofort und gilt über das Konto auf allen Geräten (#51).
 */
@Component({
  selector: 'gp-appearance-settings',
  imports: [Button, Card, ChoiceRow, Switch, TranslatePipe],
  template: `
    <gp-card class="rows">
      <gp-choice-row
        data-testid="settings-theme"
        [label]="'settings.appearance.theme' | translate"
        [hint]="'settings.appearance.themeHint' | translate"
        [options]="themes()"
        [value]="preferences.theme()"
        (valueChange)="settings.update({ theme: $event })"
      />
      <gp-switch
        [label]="'settings.appearance.reduceMotion' | translate"
        [hint]="'settings.appearance.reduceMotionHint' | translate"
        [value]="preferences.reduceMotion()"
        (valueChange)="settings.update({ reduceMotion: $event })"
      />
      <gp-switch
        data-testid="settings-single-keys"
        [label]="'settings.appearance.singleKeys' | translate"
        [hint]="'settings.appearance.singleKeysHint' | translate"
        [value]="settings.singleKeyShortcuts()"
        (valueChange)="settings.update({ singleKeyShortcuts: $event })"
      />
      <button gpButton="secondary" type="button" class="shortcuts" (click)="showShortcuts()">
        {{ 'settings.appearance.shortcuts' | translate }}
      </button>
      <gp-choice-row
        data-testid="settings-weight-unit"
        [label]="'settings.appearance.weightUnit' | translate"
        [options]="units()"
        [value]="preferences.weightUnit()"
        (valueChange)="settings.update({ weightUnit: $event })"
      />
      <gp-choice-row
        data-testid="settings-language"
        [label]="'settings.appearance.language' | translate"
        [options]="languages"
        [value]="preferences.language()"
        (valueChange)="settings.update({ language: $event })"
      />
      <gp-choice-row
        [label]="'settings.appearance.weekStart' | translate"
        [options]="weekStarts()"
        [value]="preferences.weekStart()"
        (valueChange)="settings.update({ weekStart: $event })"
      />
      <p class="example">
        <span class="label">{{ 'settings.appearance.example' | translate }}</span>
        <span class="gp-num" data-testid="settings-example">{{
          'settings.appearance.exampleText' | translate: example()
        }}</span>
      </p>
    </gp-card>
  `,
  styles: `
    .rows {
      display: grid;
      gap: var(--gp-space-2);
    }

    .shortcuts {
      justify-self: start;
    }

    .example {
      display: grid;
      gap: var(--gp-space-1);
      padding-block-start: var(--gp-space-2);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AppearanceSettings {
  protected readonly preferences = inject(PreferencesService);
  protected readonly settings = inject(SettingsService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly injector = inject(Injector);

  /** Übersicht auch ohne Einzeltasten-Kürzel und ohne Tastatur erreichbar (#127). */
  protected showShortcuts(): void {
    void openShortcutHelp(this.injector);
  }

  /** Sprachnamen stehen immer in der eigenen Sprache („English“ auch in der deutschen Oberfläche). */
  protected readonly languages: readonly ChoiceOption<Language>[] = LANGUAGES.map((value) => ({
    value,
    label: value === 'de' ? 'Deutsch' : 'English',
  }));

  protected readonly themes = computed<readonly ChoiceOption<ThemeChoice>[]>(() => {
    this.format.language();
    return (['system', 'light', 'dark'] as const).map((value) => ({
      value,
      label: this.text(`settings.appearance.theme_${value}`),
    }));
  });

  protected readonly units = computed<readonly ChoiceOption<WeightUnit>[]>(() => {
    this.format.language();
    return (['kg', 'lb'] as const).map((value) => ({
      value,
      label: this.text(`settings.appearance.unit_${value}`),
    }));
  });

  /** Tagesnamen aus Intl in der gewählten Sprache. */
  protected readonly weekStarts = computed<readonly ChoiceOption<WeekStart>[]>(() => {
    const weekday = new Intl.DateTimeFormat(this.format.language(), {
      weekday: 'long',
      timeZone: 'UTC',
    });
    // 5. Januar 2026 ist ein Montag
    return WEEK_STARTS.map((value) => ({
      value,
      label: weekday.format(new Date(Date.UTC(2026, 0, 4 + value))),
    }));
  });

  /** Beispielwerte, damit die Wirkung sofort sichtbar ist. */
  protected readonly example = computed(() => {
    this.format.language();
    return {
      weight: this.format.weight(82.5, this.preferences.weightUnit()),
      duration: this.format.duration(3930),
      date: this.format.date(new Date(), 'long'),
    };
  });

  private text(key: string): string {
    return this.translate.instant(key) as string;
  }
}

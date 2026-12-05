import {
  ChangeDetectionStrategy,
  Component,
  computed,
  ElementRef,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  type ImportCount,
  type ImportError,
  type ImportSummary,
  type ImportWeightUnit,
  UserDataImportService,
  importErrorOf,
  importParts,
} from '../../core/data/user-data-import.service';
import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Segmented, type SegmentOption } from '../../shared/ui/form/segmented';
import { Switch } from '../../shared/ui/form/switch';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

type Step = 'idle' | 'uploading' | 'preview' | 'importing' | 'done';

/**
 * „Daten importieren“ in App und Daten (#94, FA-SET-07): Datei wählen, hochladen mit Fortschritt, Vorschau (was
 * übernommen wird, was schon vorhanden ist, was nicht übernommen wird), Einstellungen nur auf Wunsch, danach eine
 * Zusammenfassung. LOCALlift-Sicherungen (#95, MIG-01 bis MIG-04) zeigen zusätzlich Fassung, was ihnen fehlt, die der
 * Bibliothek zugeordneten Übungen und Hinweise; nennt die Datei Pfund, fragt die Vorschau nach der Einheit der
 * Gewichte ohne eigene Einheit. Nur mit Verbindung (`gpOnlineOnly`), weil der Server die Datei prüft und abgleicht.
 */
@Component({
  selector: 'gp-import-settings',
  imports: [Button, Card, OnlineOnly, Segmented, Switch, TranslatePipe],
  template: `
    <gp-card>
      <h3 class="title" id="settings-import-title">{{ 'settings.import.title' | translate }}</h3>
      <p class="hint">{{ 'settings.import.hint' | translate }}</p>
      <input
        #fileInput
        class="file"
        type="file"
        tabindex="-1"
        aria-hidden="true"
        accept="application/json,.json"
        data-testid="settings-import-file"
        (change)="picked($event)"
      />
      @switch (step()) {
        @case ('uploading') {
          <label class="progress">
            <span>{{ 'settings.import.uploading' | translate }}</span>
            <progress max="100" [value]="progress()"></progress>
          </label>
        }
        @case ('importing') {
          <label class="progress">
            <span>{{ 'settings.import.importing' | translate }}</span>
            <progress max="100" [value]="progress()"></progress>
          </label>
        }
        @case ('preview') {
          @if (summary(); as preview) {
            <div class="summary" data-testid="settings-import-preview" aria-live="polite">
              <p>
                <strong>{{ 'settings.import.created' | translate }}</strong>
                {{ parts(preview, 'created') }}
              </p>
              @if (parts(preview, 'existing'); as existing) {
                <p>
                  <strong>{{ 'settings.import.existing' | translate }}</strong>
                  {{ existing }}
                </p>
              }
              @if (parts(preview, 'conflicts'); as conflicts) {
                <p>
                  <strong>{{ 'settings.import.conflicts' | translate }}</strong>
                  {{ conflicts }}
                </p>
              }
              <p>
                <strong>{{ 'settings.import.notTransferred' | translate }}</strong>
                {{ 'settings.import.notTransferredList' | translate }}
              </p>
              @if (preview.format === 'localift') {
                <p data-testid="settings-import-source">
                  {{
                    'settings.import.localift.source'
                      | translate: { version: preview.source.version }
                  }}
                  @if (preview.source.libraryExercises > 0) {
                    {{
                      'settings.import.localift.library'
                        | translate: { count: formatNumber(preview.source.libraryExercises) }
                    }}
                  }
                </p>
              }
              @if (missing(preview); as missingText) {
                <p data-testid="settings-import-missing">
                  <strong>{{ 'settings.import.missing' | translate }}</strong>
                  {{ missingText }}
                  {{ 'settings.import.missingHint' | translate }}
                </p>
              }
              @for (notice of preview.source.notices; track notice) {
                <p class="hint" [attr.data-testid]="'settings-import-notice-' + notice">
                  {{ 'settings.import.notice.' + notice | translate }}
                </p>
              }
            </div>
            @if (preview.source.weightUnitQuestion) {
              <gp-segmented
                data-testid="settings-import-weight-unit"
                [label]="'settings.import.weightUnit' | translate"
                [options]="weightUnitOptions()"
                [value]="weightUnit()"
                (valueChange)="changeWeightUnit($any($event))"
              />
              <p class="hint">{{ 'settings.import.weightUnitHint' | translate }}</p>
            }
            @if (preview.settingsApplicable) {
              <gp-switch
                data-testid="settings-import-settings"
                [label]="'settings.import.includeSettings' | translate"
                [hint]="'settings.import.includeSettingsHint' | translate"
                [value]="includeSettings()"
                (valueChange)="includeSettings.set($event)"
              />
            } @else if (preview.settingsInFile) {
              <p class="hint" data-testid="settings-import-settings-kept">
                {{ 'settings.import.settingsKept' | translate }}
              </p>
            }
            <div class="actions">
              <!-- Nur online; nicht über gpOnlineOnly, weil es „disabled“ selbst setzt -->
              <button
                gpButton="primary"
                type="button"
                data-testid="settings-import-apply"
                [disabled]="!hasChanges(preview) || connectivity.offline()"
                [attr.aria-describedby]="connectivity.offline() ? 'settings-import-offline' : null"
                (click)="apply()"
              >
                {{ 'settings.import.apply' | translate }}
              </button>
              <button gpButton="text" type="button" (click)="reset()">
                {{ 'settings.import.cancel' | translate }}
              </button>
            </div>
            @if (connectivity.offline()) {
              <p id="settings-import-offline" class="hint">
                {{ 'settings.import.offline' | translate }}
              </p>
            }
          }
        }
        @case ('done') {
          @if (summary(); as result) {
            <p class="summary" data-testid="settings-import-done" aria-live="polite">
              {{ 'settings.import.done' | translate: { parts: parts(result, 'created') } }}
            </p>
          }
        }
      }
      @if (error(); as problem) {
        <p class="error" role="alert" data-testid="settings-import-error">
          {{ problem.key | translate: problem.params }}
        </p>
      }
      @if (step() === 'idle' || step() === 'done') {
        <button
          gpButton="secondary"
          type="button"
          data-testid="settings-import"
          gpOnlineOnly="settings.import.offline"
          (click)="chooseFile()"
        >
          {{ 'settings.import.choose' | translate }}
        </button>
      }
    </gp-card>
  `,
  styles: `
    gp-card {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-2);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .file {
      display: none;
    }

    .progress {
      display: grid;
      gap: var(--gp-space-1);
      inline-size: 100%;
      font: var(--gp-text-body-s);
    }

    progress {
      inline-size: 100%;
      accent-color: var(--gp-color-action);
    }

    .summary {
      display: grid;
      gap: var(--gp-space-1);
      font: var(--gp-text-body-s);
    }

    gp-switch,
    gp-segmented {
      inline-size: 100%;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .error {
      color: var(--gp-color-error-text);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ImportSettings {
  protected readonly connectivity = inject(ConnectivityService);
  private readonly imports = inject(UserDataImportService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly toasts = inject(ToastService);
  private readonly fileInput = viewChild.required<ElementRef<HTMLInputElement>>('fileInput');

  protected readonly step = signal<Step>('idle');
  protected readonly progress = signal(0);
  protected readonly summary = signal<ImportSummary | null>(null);
  protected readonly error = signal<ImportError | null>(null);
  protected readonly includeSettings = signal(false);
  protected readonly weightUnit = signal<ImportWeightUnit | null>(null);
  protected readonly weightUnitOptions = computed<SegmentOption[]>(() =>
    (['kg', 'lb'] as const).map((unit) => ({
      value: unit,
      label: this.translate.instant(`settings.import.unit.${unit}`) as string,
    })),
  );
  private file: File | null = null;

  protected chooseFile(): void {
    const input = this.fileInput().nativeElement;
    input.value = '';
    input.click();
  }

  protected picked(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (file) void this.preview(file);
  }

  /**
   * Lädt die Datei für die Vorschau hoch; derselbe Lauf wie der Import, nur zurückgerollt. Mit `weightUnit` (andere
   * Antwort auf die Frage nach der Einheit) läuft die Vorschau erneut, weil „schon vorhanden“ und „abweichend“ bei einem
   * zweiten Import von der Einheit abhängen; der Schalter für die Einstellungen bleibt dann stehen.
   */
  async preview(file: File, weightUnit?: ImportWeightUnit): Promise<void> {
    this.file = file;
    this.error.set(null);
    this.summary.set(null);
    if (!weightUnit) this.includeSettings.set(false);
    this.weightUnit.set(null);
    this.progress.set(0);
    this.step.set('uploading');
    try {
      const summary = await this.imports.preview(
        file,
        weightUnit ? { includeSettings: false, weightUnit } : { includeSettings: false },
        (share) => this.progress.set(Math.round(share * 100)),
      );
      this.summary.set(summary);
      this.weightUnit.set(summary.source.weightUnitQuestion ? summary.source.weightUnit : null);
      this.step.set('preview');
    } catch (error) {
      this.fail(error);
    }
  }

  protected changeWeightUnit(unit: ImportWeightUnit | null): void {
    if (!unit || unit === this.weightUnit() || !this.file) return;
    void this.preview(this.file, unit);
  }

  protected async apply(): Promise<void> {
    if (!this.file) return;
    this.error.set(null);
    this.progress.set(0);
    this.step.set('importing');
    try {
      this.summary.set(
        await this.imports.apply(
          this.file,
          { includeSettings: this.includeSettings(), weightUnit: this.weightUnit() ?? undefined },
          (share) => this.progress.set(Math.round(share * 100)),
        ),
      );
      this.file = null;
      this.step.set('done');
      this.toasts.show(this.translate.instant('settings.import.toast') as string);
    } catch (error) {
      this.fail(error);
      this.step.set('preview');
    }
  }

  protected reset(): void {
    this.file = null;
    this.summary.set(null);
    this.error.set(null);
    this.step.set('idle');
  }

  /** Mindestens etwas Neues oder Einstellungen zum Übernehmen. */
  protected hasChanges(summary: ImportSummary): boolean {
    return (
      importParts(summary, 'created').length > 0 ||
      (summary.settingsApplicable && this.includeSettings())
    );
  }

  /** „12 Pläne, 340 Einheiten“; ohne Zahlen „nichts“. */
  protected parts(summary: ImportSummary, kind: keyof ImportCount): string {
    const parts = importParts(summary, kind).map((part) =>
      this.translate.instant(`settings.import.category.${part.category}`, {
        count: this.format.number(part.count),
      }),
    );
    if (kind !== 'created' && parts.length === 0) return '';
    return parts.length === 0
      ? (this.translate.instant('settings.import.nothing') as string)
      : parts.join(', ');
  }

  /** „Einstellungen, Ernährung“: was die Fassung der Datei nicht enthalten kann; sonst leer. */
  protected missing(summary: ImportSummary): string {
    return summary.source.missing
      .map((section) => this.translate.instant(`settings.import.section.${section}`) as string)
      .join(', ');
  }

  protected formatNumber(value: number): string {
    return this.format.number(value);
  }

  private fail(error: unknown): void {
    this.error.set(importErrorOf(error));
    if (this.step() === 'uploading') this.step.set('idle');
  }
}

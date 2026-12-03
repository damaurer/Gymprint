import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { errorKeyOf } from '../../core/invitations/invitation';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';
import { DeviceCatalogApi, type Manufacturer } from './device-catalog-api';
import {
  type ManufacturerSource,
  ManufacturerSourcesApi,
  type RunDetail,
  SOURCE_COLUMNS,
  type SourceColumn,
  type SourceInput,
  type SyncRun,
} from './manufacturer-sources-api';

/** Höchstgröße einer Datei wie `FileManufacturerAdapter.MAX_BYTES`. */
export const MAX_FILE_BYTES = 10 * 1024 * 1024;

/** Prüfung vor dem Hochladen: nur CSV oder Excel (xlsx), höchstens 10 MB; sonst der Schlüssel des Grunds. */
export function fileProblem(file: { name: string; size: number }): string | null {
  if (!/\.(csv|xlsx)$/i.test(file.name)) return 'admin.sources.fileFormat';
  if (file.size === 0) return 'admin.sources.reason.empty';
  if (file.size > MAX_FILE_BYTES) return 'admin.sources.reason.too-large';
  return null;
}

/** Status einer Quelle in der Liste: Text und Ton des Farbpunkts (`aktuell`, `12 Änderungen offen`, …). */
export interface SourceStatus {
  readonly key: string;
  readonly params?: Record<string, unknown>;
  readonly tone: 'up' | 'warn' | 'down' | 'off';
}

export function sourceStatus(source: ManufacturerSource): SourceStatus {
  if (source.state === 'ended') return { key: 'admin.sources.status.ended', tone: 'off' };
  if (source.state === 'inactive') return { key: 'admin.sources.state.inactive', tone: 'off' };
  if (source.running) return { key: 'admin.sources.status.running', tone: 'warn' };
  if (source.state === 'paused') return { key: 'admin.sources.state.paused', tone: 'down' };
  if (source.lastResult === 'failed')
    return { key: 'admin.sources.status.lastFailed', tone: 'down' };
  if (source.openReviews > 0) {
    return {
      key: 'admin.sources.status.open',
      params: { count: source.openReviews },
      tone: 'warn',
    };
  }
  return { key: 'admin.sources.status.current', tone: 'up' };
}

/** Was zum Aktivieren fehlt (Schlüssel der Hinweise); leer = Aktivieren möglich. */
export function activationMissing(source: ManufacturerSource): string[] {
  const missing: string[] = [];
  if (!/^docs\/hersteller\/quellen\.md#[a-z0-9-]+$/.test(source.licenseRef)) {
    missing.push('admin.sources.missing.license');
  }
  if (!source.targetAllowed) missing.push('admin.sources.missing.target');
  if (!source.trialPassed) missing.push('admin.sources.missing.trial');
  return missing;
}

/**
 * Spaltenzuordnung als Text, eine Zeile je Spalte: `model_name = Bezeichnung`. Leere Zeilen und unbekannte Spalten
 * fallen weg; der Server prüft erneut.
 */
export function parseColumnMapping(text: string): Partial<Record<SourceColumn, string>> {
  const mapping: Partial<Record<SourceColumn, string>> = {};
  for (const line of text.split('\n')) {
    const index = line.indexOf('=');
    if (index < 0) continue;
    const key = line.slice(0, index).trim() as SourceColumn;
    const value = line.slice(index + 1).trim();
    if ((SOURCE_COLUMNS as readonly string[]).includes(key) && value) mapping[key] = value;
  }
  return mapping;
}

export function formatColumnMapping(
  mapping: Readonly<Partial<Record<SourceColumn, string>>>,
): string {
  return SOURCE_COLUMNS.filter((column) => mapping[column])
    .map((column) => `${column} = ${mapping[column]}`)
    .join('\n');
}

/**
 * Herstellerquellen (`AdminHerstellerquellen`, #133, #134, FA-ADM-10, ADR 0105, ADR 0106): Liste mit Status als Text und
 * Farbpunkt (Karten auf dem Smartphone), Quelle anlegen (nur „Datei“, ADR 0103) und ändern, Datei mit Stand hochladen
 * (Format- und Größenprüfung, Probelauf mit Spaltenvorschau), aktivieren (erklärt, was fehlt), pausieren, „Jetzt
 * abfragen“ (gesperrt, solange ein Lauf aktiv ist), beenden (Rückfrage mit Anzahl) und jede Abfrage im Detail mit
 * neuen, geänderten und eingestellten Modellen, Prüfpunkten und Fehlern. Die Prüfpunkte selbst entscheidet die
 * Prüfliste (`/admin/review`). Alles nur online.
 */
@Component({
  selector: 'gp-admin-manufacturer-sources',
  imports: [
    AdminPage,
    Button,
    Card,
    DataCell,
    DataTable,
    Field,
    Input,
    NgTemplateOutlet,
    RouterLink,
    TranslatePipe,
  ],
  template: `
    <gp-admin-page
      [title]="'admin.sources.title' | translate"
      [description]="'admin.sources.description' | translate"
    >
      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <section class="section" aria-labelledby="source-list">
        <h3 id="source-list" class="section-title">{{ 'admin.sources.sources' | translate }}</h3>
        <gp-data-table
          [caption]="'admin.sources.sources' | translate"
          [columns]="[
            { key: 'name', label: 'admin.sources.manufacturer' | translate },
            { key: 'status', label: 'admin.deviceCatalog.state' | translate },
            { key: 'kind', label: 'admin.sources.sourceKind' | translate },
            { key: 'lastRun', label: 'admin.sources.lastRun' | translate, numeric: true },
            { key: 'nextRun', label: 'admin.sources.nextRunColumn' | translate, numeric: true },
          ]"
          [rows]="sourceRows()"
          [rowKey]="sourceKey"
          selectable
          [selectedKey]="selectedId()"
          (rowSelect)="select($event.source)"
        >
          <ng-template gpCell="kind" let-row>
            {{ 'admin.sources.kinds.' + row.source.kind | translate }}
          </ng-template>
          <ng-template gpCell="status" let-row>
            <span class="status" [class]="'status ' + row.status.tone" data-testid="source-status">
              <span class="dot" aria-hidden="true"></span>
              {{ row.status.key | translate: row.status.params }}
            </span>
          </ng-template>
        </gp-data-table>
        @if (!sources().length && loaded()) {
          <p class="hint" role="status">{{ 'admin.sources.noSources' | translate }}</p>
        }
        <p class="hint">
          <a routerLink="/admin/review" [queryParams]="{ kind: 'catalog' }">{{
            'admin.sources.toReview' | translate
          }}</a>
        </p>

        @if (selected(); as source) {
          <gp-card class="detail" data-testid="source-detail">
            <h4 class="detail-title">{{ source.manufacturerName }}</h4>
            <p class="hint">
              {{ 'admin.sources.kinds.' + source.kind | translate }} ·
              {{ 'admin.sources.state.' + source.state | translate }} ·
              {{ 'admin.sources.interval' | translate: { days: source.intervalDays ?? 7 } }}
            </p>
            @if (source.state === 'paused' && source.consecutiveFailures > 0) {
              <p class="error" role="status">
                {{ 'admin.sources.pausedAfter' | translate: { count: source.consecutiveFailures } }}
              </p>
            }
            @if (!source.targetAllowed) {
              <p class="error" role="status">
                {{ 'admin.sources.targetNotAllowed' | translate }}
              </p>
            }
            @if (source.state === 'ended') {
              <p class="hint" role="status">
                {{ 'admin.sources.endedHint' | translate: { date: dateText(source.endedAt) } }}
              </p>
            }
            <p class="hint">{{ source.licenseRef }}</p>
            @if (source.attribution) {
              <p class="hint">{{ source.attribution }}</p>
            }
            @if (source.openReviews > 0) {
              <p>
                <a
                  routerLink="/admin/review"
                  [queryParams]="{ source: source.id }"
                  data-testid="source-open-reviews"
                  >{{ 'admin.sources.status.open' | translate: { count: source.openReviews } }}</a
                >
              </p>
            }
            @if (source.pendingDataAsOf) {
              <p class="hint">
                {{
                  'admin.sources.pendingFile'
                    | translate: { date: dateText(source.pendingDataAsOf) }
                }}
              </p>
            }
            @if (source.nextRunAt && source.state === 'active') {
              <p class="hint">
                {{ 'admin.sources.nextRun' | translate: { date: dateText(source.nextRunAt) } }}
              </p>
            }

            @if (source.kind === 'file' && source.state !== 'ended') {
              <div class="add">
                <gp-field [label]="'admin.sources.dataAsOf' | translate">
                  <input
                    gpInput
                    type="date"
                    data-testid="source-data-as-of"
                    [value]="dataAsOf()"
                    (input)="dataAsOf.set($any($event.target).value)"
                  />
                </gp-field>
                <gp-field
                  [label]="'admin.sources.file' | translate"
                  [hint]="'admin.sources.fileHint' | translate"
                >
                  <input
                    gpInput
                    type="file"
                    accept=".csv,text/csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    data-testid="source-file"
                    [disabled]="busy() || !dataAsOf()"
                    (change)="upload(source, $any($event.target))"
                  />
                </gp-field>
              </div>
            }
            @if (source.state === 'inactive' && missing().length) {
              <ul class="missing" data-testid="source-missing">
                @for (key of missing(); track key) {
                  <li>{{ key | translate }}</li>
                }
              </ul>
            }
            <div class="buttons">
              @if (source.kind === 'feed' && source.state !== 'ended') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="trial(source)"
                >
                  {{ 'admin.sources.trial' | translate }}
                </button>
              }
              @if (source.state === 'inactive') {
                <button
                  gpButton
                  type="button"
                  data-testid="source-activate"
                  [disabled]="busy() || missing().length > 0"
                  (click)="activate(source)"
                >
                  {{ 'admin.deviceCatalog.activate' | translate }}
                </button>
              }
              @if (source.state === 'active' || source.state === 'paused') {
                <button
                  gpButton
                  type="button"
                  data-testid="source-run"
                  [disabled]="busy() || source.running"
                  (click)="runNow(source)"
                >
                  {{ 'admin.sources.runNow' | translate }}
                </button>
              }
              @if (source.state === 'active') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="pause(source)"
                >
                  {{ 'admin.sources.pause' | translate }}
                </button>
              }
              @if (source.state === 'paused') {
                <button
                  gpButton="secondary"
                  type="button"
                  [disabled]="busy()"
                  (click)="resume(source)"
                >
                  {{ 'admin.sources.resume' | translate }}
                </button>
              }
              @if (source.state !== 'ended') {
                <button
                  gpButton="danger"
                  type="button"
                  data-testid="source-end"
                  [disabled]="busy() || source.running"
                  (click)="end(source)"
                >
                  {{ 'admin.sources.end' | translate }}
                </button>
              }
            </div>
            @if (source.running) {
              <p class="hint" role="status">{{ 'admin.sources.runningHint' | translate }}</p>
            }

            @if (lastTrial(); as run) {
              <div class="preview" data-testid="source-preview">
                <h5 class="sub-title">{{ 'admin.sources.preview' | translate }}</h5>
                <p>{{ runText(run) }}</p>
                @if (run.errorKind) {
                  <p class="error">
                    {{ 'admin.sources.reason.' + run.errorKind | translate }}
                  </p>
                }
                @if (run.preview; as preview) {
                  @if (preview.columns?.length) {
                    <gp-data-table
                      data-testid="source-columns"
                      [caption]="'admin.sources.columns' | translate"
                      [columns]="[
                        { key: 'column', label: 'admin.sources.templateColumn' | translate },
                        { key: 'file', label: 'admin.sources.fileColumn' | translate },
                        { key: 'samples', label: 'admin.sources.firstValues' | translate },
                      ]"
                      [rows]="columnRows(run)"
                      [rowKey]="columnKey"
                    />
                    @if (preview.unmapped?.length) {
                      <p class="hint">
                        {{
                          'admin.sources.unmapped'
                            | translate: { names: preview.unmapped?.join(', ') }
                        }}
                      </p>
                    }
                  }
                  <p>
                    {{
                      'admin.sources.impact'
                        | translate: { gyms: preview.gyms ?? 0, equipment: preview.equipment ?? 0 }
                    }}
                  </p>
                  <ul class="samples">
                    @for (line of preview.samples?.created ?? []; track $index) {
                      <li>+ {{ line }}</li>
                    }
                    @for (line of preview.samples?.updated ?? []; track $index) {
                      <li>~ {{ line }}</li>
                    }
                    @for (line of preview.samples?.discontinued ?? []; track $index) {
                      <li>− {{ line }}</li>
                    }
                    @for (error of preview.rowErrors ?? []; track $index) {
                      <li class="error">
                        {{
                          'admin.sources.rowError'
                            | translate
                              : {
                                  row: error.row,
                                  reason: 'admin.sources.reason.' + error.reason | translate,
                                }
                        }}
                      </li>
                    }
                  </ul>
                }
              </div>
            }

            <h5 class="sub-title">{{ 'admin.sources.runs' | translate }}</h5>
            <ul class="log" data-testid="source-runs">
              @for (run of runs(); track run.id) {
                <li>
                  <button
                    type="button"
                    class="run-link"
                    [attr.aria-current]="run.id === runDetail()?.run?.id ? 'true' : null"
                    (click)="openRun(source, run)"
                  >
                    {{ dateText(run.startedAt) }} ·
                    {{ 'admin.sources.trigger.' + run.trigger | translate }} ·
                    {{ 'admin.sources.status.' + run.status | translate }}
                  </button>
                  @if (run.status !== 'failed' && run.status !== 'unchanged') {
                    · {{ runText(run) }}
                  }
                  @if (run.errorKind) {
                    · {{ 'admin.sources.reason.' + run.errorKind | translate }}
                  }
                </li>
              } @empty {
                <li class="hint">{{ 'admin.sources.noRuns' | translate }}</li>
              }
            </ul>

            @if (runDetail(); as detail) {
              <section
                class="run-detail"
                data-testid="run-detail"
                aria-labelledby="run-detail-title"
              >
                <h5 id="run-detail-title" class="sub-title">
                  {{
                    'admin.sources.runTitle'
                      | translate
                        : {
                            date: dateText(detail.run.startedAt),
                            status: 'admin.sources.status.' + detail.run.status | translate,
                          }
                  }}
                </h5>
                <p>{{ runText(detail.run) }}</p>
                @if (detail.changes.length) {
                  <gp-data-table
                    [caption]="'admin.sources.models' | translate"
                    [columns]="[
                      { key: 'name', label: 'admin.sources.model' | translate },
                      { key: 'change', label: 'admin.sources.change' | translate },
                      { key: 'before', label: 'admin.sources.before' | translate },
                      { key: 'after', label: 'admin.sources.after' | translate },
                      {
                        key: 'equipment',
                        label: 'admin.sources.equipment' | translate,
                        numeric: true,
                      },
                    ]"
                    [rows]="changeRows()"
                    [rowKey]="changeKey"
                  />
                  @if (detail.changesTruncated) {
                    <p class="hint">{{ 'admin.sources.truncated' | translate }}</p>
                  }
                }
                @if (detail.reviews.length) {
                  <h6 class="sub-title">{{ 'admin.sources.runReviews' | translate }}</h6>
                  <ul class="samples">
                    @for (item of detail.reviews; track item.id) {
                      <li>
                        {{ 'admin.catalogReview.kind.' + item.kind | translate }}:
                        {{ item.modelName }}
                        @if (item.detailText) {
                          („{{ item.detailText }}“)
                        }
                        · {{ 'admin.sources.reviewStatus.' + item.status | translate }}
                      </li>
                    }
                  </ul>
                  <p>
                    <a
                      routerLink="/admin/review"
                      [queryParams]="{ source: source.id, run: detail.run.id }"
                      >{{ 'admin.sources.reviewRun' | translate }}</a
                    >
                  </p>
                }
                @if (detail.run.errorKind) {
                  <p class="error">
                    {{ 'admin.sources.reason.' + detail.run.errorKind | translate }}
                  </p>
                }
                @if (detail.run.preview?.rowErrors?.length) {
                  <ul class="samples">
                    @for (error of detail.run.preview?.rowErrors ?? []; track $index) {
                      <li class="error">
                        {{
                          'admin.sources.rowError'
                            | translate
                              : {
                                  row: error.row,
                                  reason: 'admin.sources.reason.' + error.reason | translate,
                                }
                        }}
                      </li>
                    }
                  </ul>
                }
              </section>
            }

            @if (source.state !== 'ended') {
              <h5 class="sub-title">{{ 'admin.sources.edit' | translate }}</h5>
              <form class="form" (submit)="$event.preventDefault(); save(source)">
                <ng-container
                  *ngTemplateOutlet="
                    fields;
                    context: {
                      $implicit: edit(),
                      kind: source.kind,
                      set: patchEdit,
                      mapping: editMapping,
                      id: 'edit',
                    }
                  "
                />
                <div class="save-bar">
                  <button gpButton="secondary" type="submit" [disabled]="busy()">
                    {{ 'admin.sources.save' | translate }}
                  </button>
                </div>
              </form>
            }
          </gp-card>
        }
      </section>

      <section class="section" aria-labelledby="source-new">
        <h3 id="source-new" class="section-title">{{ 'admin.sources.new' | translate }}</h3>
        <form class="form" (submit)="$event.preventDefault(); create()">
          <gp-field [label]="'admin.sources.manufacturer' | translate">
            <select
              gpInput
              data-testid="source-manufacturer"
              (change)="newManufacturer.set($any($event.target).value)"
            >
              <option value="" [selected]="!newManufacturer()">
                {{ 'admin.sources.chooseManufacturer' | translate }}
              </option>
              @for (item of activeManufacturers(); track item.id) {
                <option [value]="item.id" [selected]="newManufacturer() === item.id">
                  {{ item.name }}
                </option>
              }
            </select>
          </gp-field>
          <!-- Nur „Datei“ nach ADR 0103; Datenfeed erst, wenn eine Quelle mit Zusage ihn braucht -->
          <p class="hint">
            {{ 'admin.sources.sourceKind' | translate }}:
            {{ 'admin.sources.kindFileOnly' | translate }}
          </p>
          <ng-container
            *ngTemplateOutlet="
              fields;
              context: {
                $implicit: draft(),
                kind: 'file',
                set: patchDraft,
                mapping: newMapping,
                id: 'new',
              }
            "
          />
          <div class="save-bar">
            <button
              gpButton
              type="submit"
              data-testid="source-create"
              [disabled]="busy() || !newManufacturer() || !draft().licenseRef.trim()"
            >
              {{ 'admin.sources.create' | translate }}
            </button>
          </div>
        </form>
      </section>

      <!-- Felder einer Quelle, gleich für „Neue Quelle“ und „Angaben“ -->
      <ng-template
        #fields
        let-value
        let-kind="kind"
        let-set="set"
        let-mapping="mapping"
        let-id="id"
      >
        @if (kind === 'feed') {
          <gp-field [label]="'admin.sources.address' | translate">
            <input
              gpInput
              type="url"
              maxlength="500"
              [attr.data-testid]="id + '-address'"
              [value]="value.address ?? ''"
              (input)="set({ address: $any($event.target).value })"
            />
          </gp-field>
          <gp-field
            [label]="'admin.sources.credential' | translate"
            [hint]="'admin.sources.credentialHint' | translate"
          >
            <input
              gpInput
              maxlength="100"
              autocomplete="off"
              [value]="value.credentialRef ?? ''"
              (input)="set({ credentialRef: $any($event.target).value })"
            />
          </gp-field>
        }
        <gp-field
          [label]="'admin.sources.license' | translate"
          [hint]="'admin.sources.licenseHint' | translate"
        >
          <input
            gpInput
            maxlength="300"
            [attr.data-testid]="id + '-license'"
            [value]="value.licenseRef"
            (input)="set({ licenseRef: $any($event.target).value })"
          />
        </gp-field>
        <gp-field
          [label]="'admin.sources.attribution' | translate"
          [hint]="'admin.sources.attributionHint' | translate"
        >
          <input
            gpInput
            maxlength="500"
            [attr.data-testid]="id + '-attribution'"
            [value]="value.attribution ?? ''"
            (input)="set({ attribution: $any($event.target).value })"
          />
        </gp-field>
        <gp-field [label]="'admin.sources.intervalDays' | translate">
          <input
            gpInput
            type="number"
            min="1"
            max="365"
            [value]="value.intervalDays ?? 7"
            (input)="set({ intervalDays: +$any($event.target).value || null })"
          />
        </gp-field>
        <gp-field
          [label]="'admin.sources.mapping' | translate"
          [hint]="'admin.sources.mappingHint' | translate"
        >
          <textarea
            gpInput
            rows="4"
            [attr.data-testid]="id + '-mapping'"
            [value]="mapping()"
            (input)="mapping.set($any($event.target).value)"
          ></textarea>
        </gp-field>
      </ng-template>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .section,
    .form,
    .preview {
      display: grid;
      gap: var(--gp-space-3);
    }

    .section-title {
      font: var(--gp-text-title-m);
    }

    .sub-title {
      font: var(--gp-text-body);
      font-weight: 700;
    }

    .buttons,
    .add {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      gap: var(--gp-space-3);
    }

    .samples,
    .log,
    .missing {
      display: grid;
      gap: var(--gp-space-2);
      padding: 0;
      list-style: none;
    }

    .missing li {
      color: var(--gp-color-notice-text);
    }

    .run-detail {
      display: grid;
      gap: var(--gp-space-3);
    }

    .run-link {
      padding: 0;
      border: 0;
      background: none;
      color: var(--gp-color-action-text);
      font: inherit;
      text-align: start;
      text-decoration: underline;
      cursor: pointer;
    }

    .run-link[aria-current='true'] {
      font-weight: 700;
    }

    /* Status als Text und Farbpunkt, nie nur über Farbe (docs/04 §5.20) */
    .status {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      font-weight: 600;
    }

    .dot {
      width: 8px;
      height: 8px;
      flex: none;
      border-radius: var(--gp-radius-full);
      background: currentColor;
    }

    .status.up {
      color: var(--gp-color-action-text);
    }

    .status.warn {
      color: var(--gp-color-notice-text);
    }

    .status.down {
      color: var(--gp-color-error-text);
    }

    .status.off {
      color: var(--gp-color-text-muted);
    }

    /* Feste Speicherleiste am Ende des einspaltigen Formulars */
    .save-bar {
      position: sticky;
      bottom: 0;
      z-index: 1;
      display: flex;
      gap: var(--gp-space-3);
      padding: var(--gp-space-3) 0;
      background: var(--gp-color-surface);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminManufacturerSources {
  private readonly api = inject(ManufacturerSourcesApi);
  private readonly catalogApi = inject(DeviceCatalogApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  protected readonly sources = signal<ManufacturerSource[]>([]);
  protected readonly manufacturers = signal<Manufacturer[]>([]);
  protected readonly runs = signal<SyncRun[]>([]);
  protected readonly selectedId = signal<string | null>(null);
  protected readonly lastTrial = signal<SyncRun | null>(null);
  protected readonly runDetail = signal<RunDetail | null>(null);
  protected readonly dataAsOf = signal(new Date().toISOString().slice(0, 10));
  protected readonly newManufacturer = signal('');
  protected readonly newMapping = signal('');
  protected readonly editMapping = signal('');
  protected readonly draft = signal<SourceInput>({
    address: null,
    credentialRef: null,
    intervalDays: 7,
    licenseRef: 'docs/hersteller/quellen.md#',
    attribution: null,
    columnMapping: {},
  });
  protected readonly edit = signal<SourceInput>(this.draft());
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);

  protected readonly sourceKey = (row: { source: ManufacturerSource }) => row.source.id;
  protected readonly columnKey = (row: { column: string }) => row.column;
  protected readonly changeKey = (row: { key: string }) => row.key;

  protected readonly sourceRows = computed(() =>
    this.sources().map((source) => ({
      source,
      name: source.manufacturerName,
      status: sourceStatus(source),
      lastRun: source.lastRunAt ? this.dateText(source.lastRunAt) : '–',
      nextRun:
        source.nextRunAt && source.state === 'active' ? this.dateText(source.nextRunAt) : '–',
    })),
  );

  protected readonly selected = computed(
    () => this.sources().find((source) => source.id === this.selectedId()) ?? null,
  );

  protected readonly activeManufacturers = computed(() =>
    this.manufacturers().filter((item) => item.active),
  );

  constructor() {
    void this.load();
  }

  protected dateText(value: string | null): string {
    return value ? this.format.date(value, 'year') : '–';
  }

  protected runText(run: SyncRun): string {
    return this.text('admin.sources.counts', {
      created: run.created,
      updated: run.updated,
      discontinued: run.discontinued,
      review: run.review,
      errors: run.errors,
    });
  }

  /** Fehlende Voraussetzungen der gewählten Quelle fürs Aktivieren. */
  protected readonly missing = computed(() => {
    const source = this.selected();
    return source ? activationMissing(source) : [];
  });

  /** Spaltenvorschau eines Probelaufs als Tabellenzeilen. */
  protected columnRows(run: SyncRun): { column: string; file: string; samples: string }[] {
    return (run.preview?.columns ?? []).map((column) => ({
      column: column.column,
      file: column.fileColumn ?? this.text('admin.sources.notFound'),
      samples: column.samples.join(' · ') || '–',
    }));
  }

  /** Modelle einer Abfrage mit Vorher und Nachher als Tabellenzeilen. */
  protected readonly changeRows = computed(() =>
    (this.runDetail()?.changes ?? []).map((change, index) => ({
      key: String(index),
      name: change.name,
      change: this.text('admin.sources.changeKind.' + change.kind),
      before: this.valuesText(change.before),
      after: this.valuesText(change.after),
      equipment: change.kind === 'updated' ? this.format.number(change.equipment) : '–',
    })),
  );

  private valuesText(values: Readonly<Record<string, unknown>> | null): string {
    if (!values) return '–';
    const parts: string[] = [];
    for (const [field, value] of Object.entries(values)) {
      if (value === null || value === undefined) continue;
      let text: string;
      if (field === 'weightMin' || field === 'weightMax' || field === 'weightStep') {
        text = this.format.weight(Number(value));
      } else if (field === 'weightKind') {
        text = this.text('gyms.weightKind.' + String(value));
      } else if (field === 'status') {
        text = this.text('admin.sources.modelStatus.' + String(value));
      } else if (field === 'hold') {
        text = this.text('admin.sources.hold');
        parts.push(text);
        continue;
      } else if (Array.isArray(value)) {
        text = value.join(', ');
      } else {
        text = String(value);
      }
      parts.push(`${this.text('admin.sources.field.' + field)}: ${text}`);
    }
    return parts.join(' · ') || '–';
  }

  protected readonly patchDraft = (change: Partial<SourceInput>): void =>
    this.draft.update((value) => ({ ...value, ...change }));

  protected readonly patchEdit = (change: Partial<SourceInput>): void =>
    this.edit.update((value) => ({ ...value, ...change }));

  protected async select(source: ManufacturerSource): Promise<void> {
    this.selectedId.set(source.id);
    this.lastTrial.set(null);
    this.runDetail.set(null);
    this.edit.set({
      address: source.address,
      credentialRef: source.credentialRef,
      intervalDays: source.intervalDays,
      licenseRef: source.licenseRef,
      attribution: source.attribution,
      columnMapping: source.columnMapping,
    });
    this.editMapping.set(formatColumnMapping(source.columnMapping));
    await this.loadRuns(source);
  }

  protected async openRun(source: ManufacturerSource, run: SyncRun): Promise<void> {
    try {
      this.runDetail.set(await this.api.runDetail(source, run.id));
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.sources.failed'));
    }
  }

  /** „Quelle beenden“ mit Rückfrage und Anzahl betroffener Modelle (ADR 0103). */
  protected async end(source: ManufacturerSource): Promise<void> {
    let impact: { models: number; equipment: number };
    try {
      impact = await this.api.endImpact(source);
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.sources.failed'));
      return;
    }
    const ok = await this.confirm.confirm({
      title: this.text('admin.sources.endTitle', { name: source.manufacturerName }),
      message: this.text('admin.sources.endMessage', impact),
      confirmLabel: this.text('admin.sources.end'),
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.end(source, impact.models);
      this.toast('admin.sources.ended');
    });
  }

  protected async create(): Promise<void> {
    await this.run(async () => {
      const created = await this.api.create({
        ...this.clean(this.draft()),
        manufacturerId: this.newManufacturer(),
        kind: 'file',
        columnMapping: parseColumnMapping(this.newMapping()),
      });
      this.newManufacturer.set('');
      this.newMapping.set('');
      this.selectedId.set(created.id);
      this.toast('admin.sources.saved');
    });
  }

  protected async save(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.update(source, {
        ...this.clean(this.edit()),
        columnMapping: parseColumnMapping(this.editMapping()),
      });
      this.toast('admin.sources.saved');
    });
  }

  protected async upload(source: ManufacturerSource, input: HTMLInputElement): Promise<void> {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    const problem = fileProblem(file);
    if (problem) {
      this.toast(problem);
      return;
    }
    await this.run(async () => {
      this.lastTrial.set(await this.api.upload(source, await file.arrayBuffer(), this.dataAsOf()));
    });
  }

  protected async trial(source: ManufacturerSource): Promise<void> {
    await this.run(async () => this.lastTrial.set(await this.api.trial(source)));
  }

  protected async activate(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.activate(source);
      this.toast('admin.sources.activated');
    });
  }

  protected async pause(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.pause(source);
    });
  }

  protected async resume(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      await this.api.resume(source);
    });
  }

  protected async runNow(source: ManufacturerSource): Promise<void> {
    await this.run(async () => {
      const result = await this.api.run(source);
      this.toasts.show(
        `${this.text('admin.sources.status.' + result.status)} · ${this.runText(result)}`,
      );
    });
  }

  private clean(input: SourceInput): SourceInput {
    return {
      ...input,
      address: input.address?.trim() || null,
      credentialRef: input.credentialRef?.trim() || null,
      licenseRef: input.licenseRef.trim(),
      attribution: input.attribution?.trim() || null,
    };
  }

  private async loadRuns(source: ManufacturerSource): Promise<void> {
    try {
      this.runs.set(await this.api.runs(source));
    } catch {
      this.failed.set(true);
    }
  }

  private async load(): Promise<void> {
    try {
      const [sources, manufacturers] = await Promise.all([
        this.api.sources(),
        this.catalogApi.manufacturers(),
      ]);
      this.sources.set(sources);
      this.manufacturers.set(manufacturers);
      const selected = this.selected();
      if (selected) await this.loadRuns(selected);
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.sources.failed'));
    } finally {
      await this.load();
      void this.overview.load();
      this.busy.set(false);
    }
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }

  private toast(key: string): void {
    this.toasts.show(this.text(key));
  }
}

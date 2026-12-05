import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { DatePipe, NumberPipe } from '../../core/format/format.pipes';
import { errorKeyOf } from '../../core/invitations/invitation';
import { ActionBar } from '../../shared/ui/action-bar/action-bar';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented } from '../../shared/ui/form/segmented';
import { Switch } from '../../shared/ui/form/switch';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  AdminApi,
  AiCheckResult,
  AiConfigFields,
  AiModelConfig,
  AiOverview,
  AiPurpose,
} from './admin-api';
import { AdminPage } from './admin-page';
import { AdminAiCosts } from './ai-costs';
import { AdminBilling } from './billing-admin';
import { AdminAiRuns } from './ai-runs';

/** Formularwerte als Text, wie die Felder sie liefern. */
interface FormState {
  readonly provider: string;
  readonly region: string;
  readonly model: string;
  readonly apiKeyRef: string;
  readonly contextWindow: string;
  readonly temperature: string;
  readonly maxIterations: string;
  readonly dailyQuota: string;
  readonly concurrency: string;
  readonly debugAllowed: boolean;
}

type NumberField = 'contextWindow' | 'maxIterations' | 'dailyQuota' | 'concurrency';

/** Grenzen wie auf dem Server (AiAdminResource.ConfigFields). */
const LIMITS: Record<NumberField, readonly [number, number]> = {
  contextWindow: [1000, 2_000_000],
  maxIterations: [1, 50],
  dailyQuota: [0, 1000],
  concurrency: [1, 64],
};

const KEY_REFERENCE = /^GYMPRINT_AI_KEY_[A-Z0-9_]{1,56}$/;

interface ConfigRow {
  readonly config: AiModelConfig;
  readonly provider: string;
  readonly model: string;
  readonly region: string;
  readonly state: 'active' | 'tested' | 'untested';
}

/**
 * KI-Konfiguration nach dem Artboard `AdminKi` (#96, FA-ADM-02, docs/04 §5.20): je Zweck die
 * Modellkonfigurationen, ein einspaltiges Formular mit fester Speicherleiste, „Verbindung testen“ mit
 * Ergebnis je Prüfung, Aktivieren erst nach bestandenem Test, globaler Schalter, Änderungsprotokoll
 * und daneben die Auslastung heute. Der API-Schlüssel erscheint nie, nur seine Referenz.
 */
@Component({
  selector: 'gp-admin-ai',
  imports: [
    ActionBar,
    AdminAiCosts,
    AdminAiRuns,
    AdminBilling,
    AdminPage,
    Button,
    Card,
    DataCell,
    DataTable,
    DatePipe,
    Field,
    Input,
    NumberPipe,
    RouterLink,
    Segmented,
    Switch,
    TranslatePipe,
  ],
  template: `
    <gp-admin-page
      [title]="'admin.ai.title' | translate"
      [description]="'admin.ai.description' | translate"
      [detailLabel]="'admin.ai.usage.title' | translate"
    >
      <button
        gpButton="secondary"
        type="button"
        gpAdminActions
        [disabled]="busy() || !loaded()"
        (click)="startNew()"
      >
        {{ 'admin.ai.new' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <gp-card class="coach">
        <gp-switch
          [label]="'admin.ai.coach.label' | translate"
          [hint]="'admin.ai.coach.hint' | translate"
          [value]="coachSwitch()"
          [disabled]="busy() || !loaded()"
          (valueChange)="changeCoach($event)"
        />
      </gp-card>

      <gp-segmented
        [label]="'admin.ai.purpose.label' | translate"
        [options]="purposes()"
        [value]="purpose()"
        (valueChange)="choosePurpose(asPurpose($event))"
      />
      <p class="hint">{{ 'admin.ai.purpose.' + purpose() + 'Hint' | translate }}</p>

      @if (rows().length > 0) {
        <gp-data-table
          [caption]="'admin.ai.configs' | translate"
          [columns]="[
            { key: 'provider', label: 'admin.ai.field.provider' | translate },
            { key: 'model', label: 'admin.ai.field.model' | translate },
            { key: 'region', label: 'admin.ai.field.region' | translate },
            { key: 'state', label: 'admin.ai.state.label' | translate },
          ]"
          [rows]="rows()"
          [rowKey]="key"
          selectable
          [selectedKey]="selectedId()"
          (rowSelect)="select($event.config)"
        >
          <ng-template gpCell="state" let-row>
            {{ 'admin.ai.state.' + row.state | translate }}
          </ng-template>
        </gp-data-table>
      } @else if (loaded()) {
        <p class="hint">{{ 'admin.ai.none' | translate }}</p>
      }

      @if (editing()) {
        <gp-card class="form">
          <h3 class="detail-title">
            {{ (selected() ? 'admin.ai.editTitle' : 'admin.ai.newTitle') | translate }}
          </h3>
          <p class="hint">{{ 'admin.ai.anonymized' | translate }}</p>

          <gp-field [label]="'admin.ai.field.provider' | translate" [required]="true">
            <select
              gpInput
              data-testid="ai-provider"
              [value]="form().provider"
              (change)="setProvider($any($event.target).value)"
            >
              @for (provider of overview().providers; track provider.key) {
                <option [value]="provider.key" [selected]="provider.key === form().provider">
                  {{ 'admin.ai.provider.' + provider.key | translate }}
                  @if (!provider.allowed) {
                    · {{ 'admin.ai.provider.blocked' | translate }}
                  }
                </option>
              }
            </select>
          </gp-field>
          @if (providerBlocked()) {
            <p class="hint">{{ 'admin.ai.provider.blockedHint' | translate }}</p>
          }

          <gp-field [label]="'admin.ai.field.region' | translate" [required]="true">
            <select
              gpInput
              data-testid="ai-region"
              [value]="form().region"
              (change)="set('region', $any($event.target).value)"
            >
              @for (region of regions(); track region) {
                <option [value]="region" [selected]="region === form().region">
                  {{ 'admin.ai.region.' + region | translate }}
                </option>
              }
            </select>
          </gp-field>

          <gp-field
            [label]="'admin.ai.field.model' | translate"
            [hint]="'admin.ai.hint.model' | translate"
            [required]="true"
            [error]="errorFor('model')"
          >
            <input
              gpInput
              autocomplete="off"
              spellcheck="false"
              [value]="form().model"
              (input)="set('model', $any($event.target).value)"
            />
          </gp-field>

          @if (needsKey()) {
            <gp-field
              [label]="'admin.ai.field.apiKeyRef' | translate"
              [hint]="keyHint()"
              [required]="true"
              [error]="errorFor('apiKeyRef')"
            >
              <input
                gpInput
                autocomplete="off"
                spellcheck="false"
                [value]="form().apiKeyRef"
                (input)="set('apiKeyRef', $any($event.target).value)"
              />
            </gp-field>
          }

          <gp-field
            [label]="'admin.ai.field.dailyQuota' | translate"
            [hint]="'admin.ai.hint.dailyQuota' | translate"
            [error]="errorFor('dailyQuota')"
          >
            <input
              gpInput
              type="number"
              inputmode="numeric"
              [value]="form().dailyQuota"
              (input)="set('dailyQuota', $any($event.target).value)"
            />
          </gp-field>
          <gp-field
            [label]="'admin.ai.field.temperature' | translate"
            [hint]="'admin.ai.hint.temperature' | translate"
            [error]="errorFor('temperature')"
          >
            <input
              gpInput
              type="number"
              inputmode="decimal"
              step="0.05"
              [value]="form().temperature"
              (input)="set('temperature', $any($event.target).value)"
            />
          </gp-field>
          <gp-field
            [label]="'admin.ai.field.contextWindow' | translate"
            [hint]="'admin.ai.hint.contextWindow' | translate"
            [error]="errorFor('contextWindow')"
          >
            <input
              gpInput
              type="number"
              inputmode="numeric"
              [value]="form().contextWindow"
              (input)="set('contextWindow', $any($event.target).value)"
            />
          </gp-field>
          <gp-field
            [label]="'admin.ai.field.maxIterations' | translate"
            [hint]="'admin.ai.hint.maxIterations' | translate"
            [error]="errorFor('maxIterations')"
          >
            <input
              gpInput
              type="number"
              inputmode="numeric"
              [value]="form().maxIterations"
              (input)="set('maxIterations', $any($event.target).value)"
            />
          </gp-field>
          <gp-field
            [label]="'admin.ai.field.concurrency' | translate"
            [hint]="'admin.ai.hint.concurrency' | translate"
            [error]="errorFor('concurrency')"
          >
            <input
              gpInput
              type="number"
              inputmode="numeric"
              [value]="form().concurrency"
              (input)="set('concurrency', $any($event.target).value)"
            />
          </gp-field>
          <gp-switch
            [label]="'admin.ai.field.debugAllowed' | translate"
            [hint]="'admin.ai.hint.debugAllowed' | translate"
            [value]="form().debugAllowed"
            (valueChange)="setDebug($event)"
          />

          @if (testInvalidated()) {
            <p class="hint">{{ 'admin.ai.testInvalidated' | translate }}</p>
          }

          <gp-action-bar class="save">
            <button
              gpButton="secondary"
              type="button"
              [disabled]="busy() || !dirty()"
              (click)="discard()"
            >
              {{ 'admin.ai.discard' | translate }}
            </button>
            <button gpButton type="button" [disabled]="!canSave()" (click)="save()">
              {{ 'admin.ai.save' | translate }}
            </button>
          </gp-action-bar>
        </gp-card>
      }

      @if (selected(); as config) {
        <gp-card class="checks">
          <h3 class="detail-title">{{ 'admin.ai.test.title' | translate }}</h3>
          <p class="hint">
            @if (config.tested && config.testedAt) {
              {{
                'admin.ai.test.passedAt' | translate: { date: (config.testedAt | gpDate: 'time') }
              }}
            } @else {
              {{ 'admin.ai.test.required' | translate }}
            }
          </p>
          <div class="buttons">
            <button
              gpButton="secondary"
              type="button"
              [disabled]="busy() || dirty()"
              (click)="test(config)"
            >
              {{ (testing() ? 'admin.ai.test.running' : 'admin.ai.test.run') | translate }}
            </button>
            @if (config.active) {
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy() || dirty()"
                (click)="deactivate(config)"
              >
                {{ 'admin.ai.deactivate' | translate }}
              </button>
            } @else {
              <button
                gpButton
                type="button"
                [disabled]="busy() || dirty() || !config.tested || !config.providerAllowed"
                (click)="activate(config)"
              >
                {{ 'admin.ai.activate' | translate }}
              </button>
              <button
                gpButton="secondary"
                type="button"
                [disabled]="busy() || dirty()"
                (click)="remove(config)"
              >
                {{ 'admin.ai.delete' | translate }}
              </button>
            }
          </div>
          @if (dirty()) {
            <p class="hint">{{ 'admin.ai.saveFirst' | translate }}</p>
          }
          @if (providerChange(); as change) {
            <p class="notice">
              {{ 'admin.ai.privacyHint' | translate: change }}
              <a routerLink="/admin/privacy">{{ 'admin.ai.privacyLink' | translate }}</a>
            </p>
          }
          @if (results().length > 0) {
            <ul class="results" [attr.aria-label]="'admin.ai.test.results' | translate">
              @for (result of results(); track result.check) {
                <li class="result" [class]="result.status">
                  <span class="check">{{ 'admin.ai.check.' + result.check | translate }}</span>
                  <span class="status">{{ 'admin.ai.status.' + result.status | translate }}</span>
                  @if (result.status === 'passed' || result.status === 'failed') {
                    <span class="duration">{{
                      'admin.ai.test.duration' | translate: { ms: (result.durationMs | gpNumber) }
                    }}</span>
                  }
                  @if (result.errorKey) {
                    <span class="reason">{{ result.errorKey | translate }}</span>
                  }
                </li>
              }
            </ul>
          }
        </gp-card>
      }

      <section class="log" [attr.aria-labelledby]="'ai-log-title'">
        <h3 id="ai-log-title" class="detail-title">{{ 'admin.ai.log.title' | translate }}</h3>
        @if (overview().log.length === 0) {
          <p class="hint">{{ 'admin.ai.log.empty' | translate }}</p>
        } @else {
          <ul class="entries">
            @for (entry of overview().log; track entry.id) {
              <li>
                <span class="when">{{ entry.at | gpDate: 'time' }}</span>
                <span class="what">{{
                  'admin.ai.log.action.' + actionKey(entry.action) | translate
                }}</span>
                @if (entry.detail) {
                  <span class="detail-text">{{ entry.detail }}</span>
                }
              </li>
            }
          </ul>
        }
      </section>

      <gp-admin-ai-costs />

      <gp-admin-billing />

      <gp-admin-ai-runs />

      <gp-card gpAdminDetail class="usage">
        <h3 class="label">{{ 'admin.ai.usage.title' | translate }}</h3>
        <span class="calls gp-num">{{ usage().calls | gpNumber }}</span>
        <span class="hint">
          {{
            'admin.ai.usage.summary' | translate: { failures: (usage().failureRate | gpNumber: 1) }
          }}
        </span>
        @if (usage().failing) {
          <p class="error">{{ 'admin.ai.usage.failing' | translate }}</p>
        }
        <p class="hint">{{ 'admin.ai.usage.note' | translate }}</p>
      </gp-card>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .form,
    .checks {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 760px;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .save {
      padding-top: var(--gp-space-2);
      border-top: 1px solid var(--gp-color-outline);
    }

    .notice {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .results,
    .entries {
      display: grid;
      gap: var(--gp-space-2);
      padding: 0;
      list-style: none;
    }

    .result {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-1) var(--gp-space-3);
      align-items: baseline;
      padding: var(--gp-space-2) var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
    }

    .result .check {
      font-weight: 600;
    }

    .result.failed .status,
    .result.failed .reason {
      color: var(--gp-color-error-text);
    }

    .duration,
    .when,
    .detail-text {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .entries li {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-1) var(--gp-space-3);
      overflow-wrap: anywhere;
    }

    .log {
      display: grid;
      gap: var(--gp-space-3);
    }

    .usage .calls {
      font: var(--gp-text-display-s, var(--gp-text-title-l));
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminAi {
  private readonly api = inject(AdminApi);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly overview = signal<AiOverview>({
    configs: [],
    providers: [],
    coachEnabled: true,
    today: [],
    log: [],
  });
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  protected readonly testing = signal(false);
  protected readonly purpose = signal<AiPurpose>('chat');
  protected readonly selectedId = signal<string | null>(null);
  /** Neue Konfiguration im Formular, noch nicht gespeichert. */
  protected readonly creating = signal(false);
  protected readonly form = signal<FormState>(this.emptyForm());
  protected readonly results = signal<readonly AiCheckResult[]>([]);
  protected readonly key = (row: ConfigRow) => row.config.id;

  /** Stand des Schalters; folgt dem Server und springt zurück, wenn die Rückfrage abgebrochen wird. */
  protected readonly coachSwitch = signal(true);

  protected readonly purposes = computed(() => [
    { value: 'chat', label: this.translate.instant('admin.ai.purpose.chat') as string },
    { value: 'voice', label: this.translate.instant('admin.ai.purpose.voice') as string },
    {
      value: 'equipment_photo',
      label: this.translate.instant('admin.ai.purpose.equipment_photo') as string,
    },
  ]);

  protected asPurpose(value: string | null): AiPurpose {
    return value === 'voice' || value === 'equipment_photo' ? value : 'chat';
  }

  protected readonly rows = computed<ConfigRow[]>(() =>
    this.overview()
      .configs.filter((config) => config.purpose === this.purpose())
      .map((config) => ({
        config,
        provider: this.translate.instant(`admin.ai.provider.${config.provider}`) as string,
        model: config.model,
        region: this.translate.instant(`admin.ai.region.${config.region}`) as string,
        state: config.active ? 'active' : config.tested ? 'tested' : 'untested',
      })),
  );

  protected readonly selected = computed(
    () => this.overview().configs.find((config) => config.id === this.selectedId()) ?? null,
  );
  protected readonly editing = computed(() => this.creating() || this.selected() !== null);

  private readonly provider = computed(
    () =>
      this.overview().providers.find((provider) => provider.key === this.form().provider) ?? null,
  );
  protected readonly regions = computed(() => this.provider()?.regions ?? []);
  protected readonly needsKey = computed(() => this.provider()?.needsApiKey ?? false);
  protected readonly providerBlocked = computed(() => this.provider()?.allowed === false);

  protected readonly keyHint = computed(() => {
    const config = this.selected();
    const reference = this.form().apiKeyRef.trim();
    if (config && config.apiKeyRef === reference) {
      return this.translate.instant(
        config.apiKeyPresent ? 'admin.ai.hint.keyPresent' : 'admin.ai.hint.keyMissing',
      ) as string;
    }
    return this.translate.instant('admin.ai.hint.apiKeyRef') as string;
  });

  private readonly fields = computed<AiConfigFields | null>(() => {
    const form = this.form();
    const numbers = {} as Record<NumberField, number>;
    for (const field of Object.keys(LIMITS) as NumberField[]) {
      const value = this.integer(form[field], LIMITS[field]);
      if (value === null) return null;
      numbers[field] = value;
    }
    const temperature = Number(form.temperature.replace(',', '.'));
    if (form.temperature.trim() === '' || !(temperature >= 0 && temperature <= 2)) return null;
    if (!form.model.trim() || !/^[A-Za-z0-9._:/-]+$/.test(form.model.trim())) return null;
    if (this.needsKey() && !KEY_REFERENCE.test(form.apiKeyRef.trim())) return null;
    return {
      provider: form.provider,
      region: form.region,
      model: form.model.trim(),
      apiKeyRef: this.needsKey() ? form.apiKeyRef.trim() : null,
      temperature,
      debugAllowed: form.debugAllowed,
      ...numbers,
    };
  });

  protected readonly dirty = computed(() => {
    if (this.creating()) return true;
    const config = this.selected();
    if (!config) return false;
    const saved = this.formOf(config);
    const form = this.form();
    return (Object.keys(saved) as (keyof FormState)[]).some((key) => saved[key] !== form[key]);
  });

  protected readonly canSave = computed(
    () => this.dirty() && !this.busy() && this.fields() !== null,
  );

  /** Ändert der Entwurf Felder, die der Test abdeckt, muss erneut getestet werden. */
  protected readonly testInvalidated = computed(() => {
    const config = this.selected();
    if (!config?.tested || !this.dirty()) return false;
    const form = this.form();
    const saved = this.formOf(config);
    return (
      ['provider', 'region', 'model', 'apiKeyRef', 'contextWindow', 'temperature'] as const
    ).some((key) => saved[key] !== form[key]);
  });

  /** Aktivieren wechselt den Anbieter: die Datenschutzhinweise brauchen eine neue Fassung (#45). */
  protected readonly providerChange = computed(() => {
    const config = this.selected();
    if (!config || config.active) return null;
    const active = this.overview().configs.find(
      (other) => other.purpose === config.purpose && other.active,
    );
    if (!active || active.provider === config.provider) return null;
    return {
      from: this.translate.instant(`admin.ai.provider.${active.provider}`) as string,
      to: this.translate.instant(`admin.ai.provider.${config.provider}`) as string,
    };
  });

  protected readonly usage = computed(() => {
    const today = this.overview().today.find((entry) => entry.purpose === this.purpose());
    const calls = today?.calls ?? 0;
    const failures = today?.failures ?? 0;
    return {
      calls,
      failureRate: calls === 0 ? 0 : (failures / calls) * 100,
      failing: today?.failing ?? false,
    };
  });

  constructor() {
    void this.load();
  }

  protected choosePurpose(purpose: AiPurpose): void {
    this.purpose.set(purpose);
    this.selectedId.set(null);
    this.creating.set(false);
    this.results.set([]);
  }

  protected select(config: AiModelConfig): void {
    this.selectedId.set(config.id);
    this.creating.set(false);
    this.form.set(this.formOf(config));
    this.results.set([]);
  }

  protected startNew(): void {
    this.selectedId.set(null);
    this.creating.set(true);
    this.results.set([]);
    const provider =
      this.overview().providers.find((candidate) => candidate.allowed) ??
      this.overview().providers[0];
    this.form.set(this.emptyForm(provider?.key ?? ''));
  }

  protected set(field: Exclude<keyof FormState, 'debugAllowed'>, value: string): void {
    this.form.update((form) => ({ ...form, [field]: value }));
  }

  protected setDebug(value: boolean): void {
    this.form.update((form) => ({ ...form, debugAllowed: value }));
  }

  protected setProvider(key: string): void {
    const provider = this.overview().providers.find((candidate) => candidate.key === key);
    this.form.update((form) => ({
      ...form,
      provider: key,
      region: provider?.regions.includes(form.region) ? form.region : (provider?.regions[0] ?? ''),
      model: this.defaultModel(key),
    }));
  }

  protected errorFor(field: keyof FormState): string | null {
    const form = this.form();
    if (field === 'model') {
      const model = form.model.trim();
      return model && !/^[A-Za-z0-9._:/-]+$/.test(model)
        ? (this.translate.instant('admin.ai.invalid.model') as string)
        : null;
    }
    if (field === 'apiKeyRef') {
      const reference = form.apiKeyRef.trim();
      return reference && !KEY_REFERENCE.test(reference)
        ? (this.translate.instant('admin.ai.invalid.apiKeyRef') as string)
        : null;
    }
    if (field === 'temperature') {
      const value = Number(form.temperature.replace(',', '.'));
      return form.temperature.trim() !== '' && !(value >= 0 && value <= 2)
        ? (this.translate.instant('admin.ai.invalid.range', { min: 0, max: 2 }) as string)
        : null;
    }
    if (field in LIMITS) {
      const limits = LIMITS[field as NumberField];
      return this.integer(form[field as NumberField], limits) === null
        ? (this.translate.instant('admin.ai.invalid.range', {
            min: limits[0],
            max: limits[1],
          }) as string)
        : null;
    }
    return null;
  }

  protected discard(): void {
    const config = this.selected();
    if (config) {
      this.form.set(this.formOf(config));
    } else {
      this.creating.set(false);
    }
  }

  protected async save(): Promise<void> {
    const fields = this.fields();
    if (!fields || !this.canSave()) return;
    await this.run(async () => {
      const current = this.selected();
      const saved = current
        ? await this.api.changeAiConfig(current, fields)
        : await this.api.createAiConfig(this.purpose(), fields);
      await this.load();
      this.select(saved);
      this.toast('admin.ai.saved');
    });
  }

  protected async test(config: AiModelConfig): Promise<void> {
    this.testing.set(true);
    try {
      await this.run(async () => {
        const result = await this.api.testAiConfig(config);
        this.results.set(result.checks);
        this.replace(result.config);
        await this.reloadLog();
        this.toast(result.passed ? 'admin.ai.test.passed' : 'admin.ai.test.failed');
      });
    } finally {
      this.testing.set(false);
    }
  }

  protected async activate(config: AiModelConfig): Promise<void> {
    const change = this.providerChange();
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.ai.activateTitle') as string,
      message: this.translate.instant(
        change ? 'admin.ai.activateProviderMessage' : 'admin.ai.activateMessage',
        { purpose: this.translate.instant(`admin.ai.purpose.${config.purpose}`), ...change },
      ) as string,
      confirmLabel: this.translate.instant('admin.ai.activate') as string,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.activateAiConfig(config);
      await this.load();
      this.toast('admin.ai.activated');
    });
  }

  protected async deactivate(config: AiModelConfig): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.ai.deactivateTitle') as string,
      message: this.translate.instant('admin.ai.deactivateMessage', {
        purpose: this.translate.instant(`admin.ai.purpose.${config.purpose}`),
      }) as string,
      confirmLabel: this.translate.instant('admin.ai.deactivate') as string,
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.deactivateAiConfig(config);
      await this.load();
      this.toast('admin.ai.deactivated');
    });
  }

  protected async remove(config: AiModelConfig): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.ai.deleteTitle') as string,
      message: this.translate.instant('admin.ai.deleteMessage', { model: config.model }) as string,
      confirmLabel: this.translate.instant('admin.ai.delete') as string,
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.deleteAiConfig(config);
      this.selectedId.set(null);
      await this.load();
      this.toast('admin.ai.deleted');
    });
  }

  protected async changeCoach(enabled: boolean): Promise<void> {
    this.coachSwitch.set(enabled);
    if (!enabled) {
      const ok = await this.confirm.confirm({
        title: this.translate.instant('admin.ai.coach.offTitle') as string,
        message: this.translate.instant('admin.ai.coach.offMessage') as string,
        confirmLabel: this.translate.instant('admin.ai.coach.off') as string,
        danger: true,
      });
      if (!ok) {
        this.coachSwitch.set(this.overview().coachEnabled);
        return;
      }
    }
    await this.run(async () => {
      const state = await this.api.changeAiCoach(enabled);
      this.overview.update((overview) => ({ ...overview, coachEnabled: state.enabled }));
      this.coachSwitch.set(state.enabled);
      await this.reloadLog();
      this.toast(state.enabled ? 'admin.ai.coach.enabled' : 'admin.ai.coach.disabled');
    });
  }

  /** Aktionen im Protokoll: unbekannte zeigen den Rohschlüssel nicht, sondern „Änderung“. */
  protected actionKey(action: string): string {
    return KNOWN_ACTIONS.has(action) ? action.replaceAll('.', '_') : 'other';
  }

  private replace(changed: AiModelConfig): void {
    this.overview.update((overview) => ({
      ...overview,
      configs: overview.configs.map((config) => (config.id === changed.id ? changed : config)),
    }));
    if (this.selectedId() === changed.id) this.form.set(this.formOf(changed));
  }

  private async reloadLog(): Promise<void> {
    try {
      const fresh = await this.api.aiOverview();
      this.overview.update((overview) => ({ ...overview, log: fresh.log, today: fresh.today }));
    } catch {
      // Protokoll bleibt beim alten Stand; die Aktion selbst ist durch
    }
  }

  private formOf(config: AiModelConfig): FormState {
    return {
      provider: config.provider,
      region: config.region,
      model: config.model,
      apiKeyRef: config.apiKeyRef ?? '',
      contextWindow: String(config.contextWindow),
      temperature: String(config.temperature),
      maxIterations: String(config.maxIterations),
      dailyQuota: String(config.dailyQuota),
      concurrency: String(config.concurrency),
      debugAllowed: config.debugAllowed,
    };
  }

  private emptyForm(provider = ''): FormState {
    const regions = this.overview().providers.find((p) => p.key === provider)?.regions ?? [];
    return {
      provider,
      region: regions[0] ?? '',
      model: provider ? this.defaultModel(provider) : '',
      apiKeyRef: '',
      contextWindow: '128000',
      temperature: '0.3',
      maxIterations: '8',
      dailyQuota: '10',
      concurrency: '4',
      debugAllowed: false,
    };
  }

  private defaultModel(key: string): string {
    const provider = this.overview().providers.find((candidate) => candidate.key === key);
    if (!provider) return '';
    const purpose = this.purpose();
    if (purpose === 'equipment_photo') return provider.defaultPhotoModel;
    return purpose === 'voice' ? provider.defaultVoiceModel : provider.defaultChatModel;
  }

  private integer(text: string, [min, max]: readonly [number, number]): number | null {
    if (text.trim() === '') return null;
    const value = Number(text);
    return Number.isInteger(value) && value >= min && value <= max ? value : null;
  }

  private async load(): Promise<void> {
    try {
      const overview = await this.api.aiOverview();
      this.overview.set(overview);
      this.coachSwitch.set(overview.coachEnabled);
      this.failed.set(false);
      const config = this.selected();
      if (config) this.form.set(this.formOf(config));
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
      this.toast(errorKeyOf(error, 'admin.ai.failed'));
      await this.load();
    } finally {
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}

const KNOWN_ACTIONS = new Set([
  'ai.config.create',
  'ai.config.change',
  'ai.config.delete',
  'ai.config.test.passed',
  'ai.config.test.failed',
  'ai.config.activate',
  'ai.config.deactivate',
  'ai.coach.enable',
  'ai.coach.disable',
]);

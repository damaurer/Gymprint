import { LiveAnnouncer } from '@angular/cdk/a11y';
import { CdkDrag, CdkDragDrop, CdkDragHandle, CdkDropList } from '@angular/cdk/drag-drop';
import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { RelativeTimePipe } from '../../core/format/format.pipes';
import { FormatService } from '../../core/format/format.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Input } from '../../shared/ui/form/field';
import { Switch } from '../../shared/ui/form/switch';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminOverviewStore } from './admin-overview.store';
import {
  REACTION_OCCASIONS,
  REACTION_TEXT_MAX,
  RivalAdminApi,
  type ReactionOccasion,
  type ReactionTemplate,
  type ReactionTemplates,
  type ReactionTexts,
  type RivalReports,
} from './rival-admin-api';
import { reportOrigin, reportTitle } from './rival-reports';

/** Fassung der Vorschau; `en` schaltet die Sprache um. */
export type PreviewVariant = 'neutral' | 'female' | 'male';
const VARIANTS: readonly PreviewVariant[] = ['neutral', 'female', 'male'];
const LANGUAGES = ['de', 'en'] as const;

/** Was gerade bearbeitet wird; `id` leer für eine neue Vorlage. */
interface Draft {
  readonly id: string | null;
  readonly occasion: ReactionOccasion;
  readonly emoji: string;
  readonly active: boolean;
  readonly texts: ReactionTexts;
}

const EMPTY_TEXTS: ReactionTexts = {
  deNeutral: '',
  deFemale: '',
  deMale: '',
  enNeutral: '',
  enFemale: '',
  enMale: '',
};

/** Feldname je Sprache und Fassung, z. B. `deFemale`. */
export function textField(language: 'de' | 'en', variant: PreviewVariant): keyof ReactionTexts {
  return `${language}${variant[0].toUpperCase()}${variant.slice(1)}` as keyof ReactionTexts;
}

/** Text der Benachrichtigung wie `RivalTexts.reactionPush`: Format mit Emoji und Text. */
export function previewText(format: string, emoji: string | null, text: string): string {
  const label = emoji?.trim() ? `${emoji.trim()} ${text}` : text;
  return format.replace('{0}', label);
}

/** Erstes leeres oder zu langes Feld; `null`, wenn alle sechs passen. */
export function missingText(texts: ReactionTexts): keyof ReactionTexts | null {
  for (const language of LANGUAGES)
    for (const variant of VARIANTS) {
      const field = textField(language, variant);
      const value = texts[field].trim();
      if (!value || value.length > REACTION_TEXT_MAX) return field;
    }
  return null;
}

/**
 * Administration der Reaktionsvorlagen nach dem Artboard `AdminReaktionen` (#121, FA-RIVAL-14, docs/04 §5.20,
 * Benutzerhandbuch 12.4): links die Listen je Anlass mit Ziehgriff (auch per Pfeiltasten), „aus“ für deaktivierte und
 * „+ Reaktion hinzufügen“; in der Mitte das Bearbeiten mit Anlass, Schalter „Aktiv“ und der Tabelle Deutsch/Englisch ×
 * neutral/weiblich/männlich (alle sechs Pflicht) samt Beispielzeile; rechts die Vorschau der Benachrichtigung mit
 * Chips je Fassung und darunter die offenen Kontrahenten-Meldungen. Alles nur online; Änderungen wirken sofort.
 */
@Component({
  selector: 'gp-admin-reactions',
  imports: [
    Button,
    CdkDrag,
    CdkDragHandle,
    CdkDropList,
    Chip,
    Icon,
    Input,
    RelativeTimePipe,
    RouterLink,
    Switch,
    TranslatePipe,
  ],
  template: `
    <header class="head">
      <h2 class="title">{{ 'admin.reactions.title' | translate }}</h2>
      <p class="hint">{{ 'admin.reactions.description' | translate }}</p>
    </header>
    @if (failed()) {
      <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
    }
    <p id="reaction-move-hint" class="gp-sr-only">{{ 'admin.reactions.moveHint' | translate }}</p>

    <div class="layout">
      <nav class="lists" [attr.aria-label]="'admin.reactions.listsLabel' | translate">
        @for (occasion of occasions; track occasion) {
          <h3 class="occasion" [class]="occasion" [id]="'reactions-' + occasion">
            {{ 'admin.reactions.occasion.' + occasion | translate }}
          </h3>
          <ul
            class="items"
            role="list"
            cdkDropList
            cdkDropListLockAxis="y"
            [attr.aria-labelledby]="'reactions-' + occasion"
            [attr.data-testid]="'reactions-list-' + occasion"
            [cdkDropListDisabled]="busy()"
            (cdkDropListDropped)="dropped(occasion, $event)"
          >
            @for (template of byOccasion()[occasion]; track template.id; let i = $index) {
              <li
                class="item"
                cdkDrag
                [class.selected]="draft()?.id === template.id"
                [class.off]="!template.active"
                data-testid="reaction-item"
              >
                <button
                  class="handle"
                  type="button"
                  cdkDragHandle
                  aria-describedby="reaction-move-hint"
                  [attr.aria-label]="
                    'admin.reactions.move'
                      | translate
                        : {
                            name: template.texts.deNeutral,
                            position: i + 1,
                            count: byOccasion()[occasion].length,
                          }
                  "
                  (keydown.arrowup)="$event.preventDefault(); step(occasion, i, -1)"
                  (keydown.arrowdown)="$event.preventDefault(); step(occasion, i, 1)"
                >
                  <gp-icon name="drag-handle" />
                </button>
                <button
                  class="pick"
                  type="button"
                  [attr.aria-current]="draft()?.id === template.id ? 'true' : null"
                  (click)="select(template)"
                >
                  <span class="pick-text">
                    @if (template.emoji) {
                      <span aria-hidden="true">{{ template.emoji }}</span>
                    }
                    {{ template.texts.deNeutral }}
                  </span>
                  @if (!template.active) {
                    <span class="off-label">{{ 'admin.reactions.off' | translate }}</span>
                  } @else if (actionIds().has(template.id)) {
                    <span class="action-label">{{
                      'admin.reactions.inNotification' | translate
                    }}</span>
                  }
                </button>
              </li>
            }
          </ul>
        }
        <button
          class="add"
          type="button"
          data-testid="reaction-add"
          [disabled]="busy()"
          (click)="add()"
        >
          {{ 'admin.reactions.add' | translate }}
        </button>
      </nav>

      <main class="editor gp-ring" [attr.aria-label]="'admin.reactions.editLabel' | translate">
        @if (draft(); as d) {
          <form class="form" novalidate (submit)="$event.preventDefault(); save()">
            <div class="editor-head">
              @if (d.id) {
                <span class="badge" [class]="d.occasion">{{
                  'admin.reactions.badge.' + d.occasion | translate
                }}</span>
              } @else {
                <div
                  class="occasion-pick"
                  role="group"
                  [attr.aria-label]="'admin.reactions.occasionLabel' | translate"
                >
                  @for (occasion of occasions; track occasion) {
                    <button
                      gpChip
                      type="button"
                      [selected]="d.occasion === occasion"
                      (click)="patch({ occasion })"
                    >
                      {{ 'admin.reactions.badge.' + occasion | translate }}
                    </button>
                  }
                </div>
              }
              <h3 class="editor-title">
                {{ d.texts.deNeutral || ('admin.reactions.new' | translate) }}
              </h3>
              <gp-switch
                class="active"
                data-testid="reaction-active"
                [label]="'admin.reactions.active' | translate"
                [value]="d.active"
                (valueChange)="patch({ active: $event })"
              />
            </div>
            <p class="hint">{{ 'admin.reactions.explain' | translate }}</p>

            <div class="table-wrap">
              <table class="texts">
                <caption class="gp-sr-only">
                  {{
                    'admin.reactions.tableCaption' | translate
                  }}
                </caption>
                <thead>
                  <tr>
                    <th scope="col">{{ 'admin.reactions.language' | translate }}</th>
                    @for (variant of variants; track variant) {
                      <th scope="col">{{ 'admin.reactions.variant.' + variant | translate }}</th>
                    }
                  </tr>
                </thead>
                <tbody>
                  @for (language of languages; track language) {
                    <tr>
                      <th scope="row">
                        {{ 'admin.reactions.languageName.' + language | translate }}
                      </th>
                      @for (variant of variants; track variant) {
                        @let field = fieldOf(language, variant);
                        <td>
                          <textarea
                            gpInput
                            class="cell"
                            rows="2"
                            required
                            [attr.maxlength]="textMax"
                            [attr.aria-invalid]="invalid() === field ? 'true' : null"
                            [attr.aria-label]="cellLabel(language, variant)"
                            [attr.data-testid]="'reaction-' + field"
                            [value]="d.texts[field]"
                            (keydown.enter)="$event.preventDefault()"
                            (input)="setText(field, $any($event.target).value, $any($event.target))"
                          ></textarea>
                        </td>
                      }
                    </tr>
                  }
                  <tr class="example">
                    <th scope="row">{{ 'admin.reactions.example' | translate }}</th>
                    @for (variant of variants; track variant) {
                      <td>{{ 'admin.reactions.exampleText.' + variant | translate }}</td>
                    }
                  </tr>
                </tbody>
              </table>
            </div>
            @if (invalid(); as field) {
              <p class="error" role="alert" data-testid="reaction-invalid">
                {{ 'admin.reactions.required' | translate: { field: fieldName(field) } }}
              </p>
            }

            <label class="emoji">
              <span class="label">{{ 'admin.reactions.emoji' | translate }}</span>
              <input
                gpInput
                type="text"
                maxlength="16"
                data-testid="reaction-emoji"
                [value]="d.emoji"
                (input)="patch({ emoji: $any($event.target).value })"
              />
            </label>

            <div class="buttons">
              @if (d.id && !selectedTemplate()?.used) {
                <button
                  gpButton="danger"
                  type="button"
                  class="delete"
                  [disabled]="busy()"
                  (click)="remove()"
                >
                  {{ 'admin.reactions.delete' | translate }}
                </button>
              }
              <button
                gpButton="secondary"
                type="button"
                data-testid="reaction-discard"
                [disabled]="busy() || !dirty()"
                (click)="discard()"
              >
                {{ 'admin.reactions.discard' | translate }}
              </button>
              <button
                gpButton="primary"
                type="submit"
                class="gp-flow"
                data-testid="reaction-save"
                [disabled]="busy() || !dirty()"
              >
                {{ 'admin.reactions.save' | translate }}
              </button>
            </div>
          </form>
        } @else if (loaded()) {
          <p class="hint">{{ 'admin.reactions.pick' | translate }}</p>
        }
      </main>

      <aside class="side" [attr.aria-label]="'admin.detail' | translate">
        <section class="panel" aria-labelledby="reaction-preview-title">
          <h3 id="reaction-preview-title" class="label">
            {{ 'admin.reactions.preview.title' | translate }}
          </h3>
          <div
            class="chips"
            role="group"
            [attr.aria-label]="'admin.reactions.preview.label' | translate"
          >
            @for (variant of variants; track variant) {
              <button
                gpChip
                type="button"
                [selected]="previewVariant() === variant"
                (click)="previewVariant.set(variant)"
              >
                {{ 'admin.reactions.variant.' + variant | translate }}
              </button>
            }
            <button
              gpChip
              type="button"
              [selected]="previewEn()"
              (click)="previewEn.set(!previewEn())"
            >
              {{ 'admin.reactions.preview.english' | translate }}
            </button>
          </div>
          <div class="notification" data-testid="reaction-preview" aria-live="polite">
            <span class="app">{{ 'admin.reactions.preview.app' | translate }}</span>
            <span class="sender">{{ 'admin.reactions.preview.sender' | translate }}</span>
            <span class="body">{{ preview() }}</span>
          </div>
        </section>

        <section class="panel" aria-labelledby="reaction-reports-title">
          <h3 id="reaction-reports-title" class="label">
            {{ 'admin.rivalReports.openTitle' | translate: { count: reports()?.openCount ?? 0 } }}
          </h3>
          @for (report of (reports()?.open ?? []).slice(0, 3); track report.id) {
            <div class="report" data-testid="reaction-report">
              <span class="report-title">{{ title(report) }}</span>
              <span class="hint">{{ origin(report) }} · {{ report.createdAt | gpRelative }}</span>
              <a
                gpButton="secondary"
                class="view"
                routerLink="../rival-reports"
                [queryParams]="{ report: report.id }"
              >
                {{ 'admin.rivalReports.view' | translate }}
              </a>
            </div>
          } @empty {
            <p class="hint">{{ 'admin.rivalReports.none' | translate }}</p>
          }
        </section>
      </aside>
    </div>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
      container-type: inline-size;
    }

    .head {
      display: grid;
      gap: var(--gp-space-1);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .layout {
      display: grid;
      gap: var(--gp-space-4);
      align-items: start;
    }

    /* Spalten nach der Breite des Inhalts, nicht des Fensters: neben der Seitenleiste bleibt sonst kein Platz für die Tabelle */
    @container (min-width: 720px) {
      .layout {
        grid-template-columns: minmax(240px, 300px) minmax(0, 1fr);
      }

      .side {
        grid-column: 1 / -1;
        grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      }
    }

    @container (min-width: 1180px) {
      .layout {
        grid-template-columns: minmax(240px, 300px) minmax(0, 1fr) minmax(260px, 320px);
      }

      .side {
        grid-column: auto;
        grid-template-columns: none;
      }
    }

    .lists,
    .editor,
    .panel {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-4);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .side {
      display: grid;
      gap: var(--gp-space-3);
    }

    .occasion {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .occasion.started,
    .badge.started {
      color: var(--gp-color-action-text);
    }

    .occasion.record,
    .badge.record {
      color: var(--gp-color-notice-text);
    }

    .occasion + .items + .occasion {
      margin-top: var(--gp-space-2);
    }

    .items {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
      min-height: 48px;
      padding: 0 var(--gp-space-2);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .item.selected {
      box-shadow: inset 0 0 0 1px var(--gp-color-action);
    }

    .item.off .pick-text {
      color: var(--gp-color-text-muted);
    }

    .handle {
      display: inline-grid;
      place-items: center;
      width: 32px;
      height: 44px;
      border: 0;
      background: transparent;
      color: var(--gp-color-text-muted);
      cursor: grab;
    }

    .pick {
      display: grid;
      flex: 1;
      align-content: center;
      justify-items: start;
      gap: 2px;
      padding: var(--gp-space-1) 0;
      min-height: 44px;
      border: 0;
      background: transparent;
      color: inherit;
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }

    .pick-text {
      overflow-wrap: break-word;
    }

    .off-label,
    .action-label {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .add {
      min-height: 44px;
      margin-top: var(--gp-space-2);
      border: 1px dashed var(--gp-color-action);
      border-radius: var(--gp-radius-m);
      background: transparent;
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      cursor: pointer;
    }

    .form {
      display: grid;
      gap: var(--gp-space-3);
    }

    .editor-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
    }

    .editor-title {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .active {
      margin-left: auto;
    }

    .badge {
      padding: var(--gp-space-1) var(--gp-space-2);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface-alt);
      font: var(--gp-text-label);
    }

    .occasion-pick,
    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-1);
    }

    .table-wrap {
      overflow-x: auto;
    }

    .texts {
      width: 100%;
      min-width: 520px;
      border-collapse: separate;
      border-spacing: var(--gp-space-2);
    }

    .texts th {
      font: var(--gp-text-label);
      text-align: start;
    }

    .texts thead th {
      color: var(--gp-color-text-muted);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    /* Mehrzeilig wie im Artboard: längere Texte bleiben ganz sichtbar statt abgeschnitten */
    .cell {
      min-height: 0;
      resize: vertical;
      field-sizing: content;
    }

    .example th,
    .example td {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .emoji {
      display: grid;
      gap: var(--gp-space-1);
      max-width: 10rem;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      justify-content: flex-end;
      gap: var(--gp-space-2);
    }

    .delete {
      margin-right: auto;
    }

    .notification {
      display: grid;
      gap: 2px;
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
    }

    .app {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-label);
    }

    .sender {
      font: var(--gp-text-title-m);
    }

    .body {
      color: var(--gp-color-text-secondary);
    }

    .report {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .report-title {
      font: var(--gp-text-title-m);
    }

    .view {
      justify-self: start;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminReactions {
  private readonly api = inject(RivalAdminApi);
  private readonly overview = inject(AdminOverviewStore);
  private readonly translate = inject(TranslateService);
  private readonly toast = inject(ToastService);
  private readonly confirm = inject(ConfirmService);
  private readonly announcer = inject(LiveAnnouncer);
  private readonly format = inject(FormatService);

  protected readonly occasions = REACTION_OCCASIONS;
  protected readonly variants = VARIANTS;
  protected readonly languages = LANGUAGES;
  protected readonly textMax = REACTION_TEXT_MAX;

  protected readonly data = signal<ReactionTemplates | null>(null);
  protected readonly reports = signal<RivalReports | null>(null);
  protected readonly draft = signal<Draft | null>(null);
  protected readonly invalid = signal<keyof ReactionTexts | null>(null);
  protected readonly previewVariant = signal<PreviewVariant>('neutral');
  protected readonly previewEn = signal(false);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);

  protected readonly byOccasion = computed(() => {
    const all = this.data()?.templates ?? [];
    return {
      started: all.filter((t) => t.occasion === 'started'),
      record: all.filter((t) => t.occasion === 'record'),
    } as Record<ReactionOccasion, ReactionTemplate[]>;
  });

  /** Die ersten aktiven je Anlass, die in der Benachrichtigung als Aktionen erscheinen. */
  protected readonly actionIds = computed(() => {
    const count = this.data()?.notificationActions ?? 2;
    const ids = new Set<string>();
    const lists = this.byOccasion();
    for (const occasion of REACTION_OCCASIONS)
      for (const template of lists[occasion].filter((t) => t.active).slice(0, count))
        ids.add(template.id);
    return ids;
  });

  protected readonly selectedTemplate = computed(() => {
    const id = this.draft()?.id;
    return id ? (this.data()?.templates.find((t) => t.id === id) ?? null) : null;
  });

  protected readonly dirty = computed(() => {
    const draft = this.draft();
    if (!draft) return false;
    const saved = this.selectedTemplate();
    if (!saved) return true;
    return (
      draft.active !== saved.active ||
      draft.emoji.trim() !== (saved.emoji ?? '') ||
      TEXT_KEYS.some((key) => draft.texts[key] !== saved.texts[key])
    );
  });

  protected readonly preview = computed(() => {
    const draft = this.draft();
    const data = this.data();
    if (!draft || !data) return '';
    const language = this.previewEn() ? 'en' : 'de';
    const text = draft.texts[textField(language, this.previewVariant())];
    return previewText(data.pushFormat[language], draft.emoji, text);
  });

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      const [templates, reports] = await Promise.all([this.api.templates(), this.api.reports()]);
      this.data.set(templates);
      this.reports.set(reports);
      this.failed.set(false);
      if (!this.draft()) {
        const first = templates.templates[0];
        if (first) this.select(first);
      } else {
        const current = templates.templates.find((t) => t.id === this.draft()?.id);
        if (current) this.select(current);
      }
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  protected select(template: ReactionTemplate): void {
    this.invalid.set(null);
    this.draft.set({
      id: template.id,
      occasion: template.occasion,
      emoji: template.emoji ?? '',
      active: template.active,
      texts: { ...template.texts },
    });
  }

  protected add(): void {
    this.invalid.set(null);
    this.draft.set({
      id: null,
      occasion: this.draft()?.occasion ?? 'started',
      emoji: '',
      active: true,
      texts: { ...EMPTY_TEXTS },
    });
  }

  protected patch(change: Partial<Omit<Draft, 'id' | 'texts'>>): void {
    const draft = this.draft();
    if (draft) this.draft.set({ ...draft, ...change });
  }

  /** Ein Text ist eine Zeile der Benachrichtigung: eingefügte Zeilenumbrüche werden Leerzeichen. */
  protected setText(field: keyof ReactionTexts, raw: string, target?: HTMLTextAreaElement): void {
    const draft = this.draft();
    if (!draft) return;
    const value = raw.replace(/\s*[\r\n]+\s*/g, ' ');
    if (target && value !== raw) target.value = value;
    this.draft.set({ ...draft, texts: { ...draft.texts, [field]: value } });
    if (this.invalid() === field && value.trim()) this.invalid.set(null);
  }

  protected discard(): void {
    const saved = this.selectedTemplate();
    if (saved) this.select(saved);
    else {
      const first = this.data()?.templates[0];
      if (first) this.select(first);
      else this.draft.set(null);
    }
  }

  protected async save(): Promise<void> {
    const draft = this.draft();
    if (!draft || this.busy()) return;
    const missing = missingText(draft.texts);
    if (missing) {
      this.invalid.set(missing);
      return;
    }
    this.busy.set(true);
    try {
      const change = {
        emoji: draft.emoji.trim() || null,
        active: draft.active,
        texts: draft.texts,
      };
      const saved = draft.id
        ? await this.api.updateTemplate(this.selectedTemplate()!, change)
        : await this.api.createTemplate({ occasion: draft.occasion, ...change });
      this.draft.set({ ...draft, id: saved.id });
      await this.reload();
      this.toast.show(this.t('admin.reactions.saved'));
    } catch (error) {
      await this.fail(error);
    } finally {
      this.busy.set(false);
    }
  }

  protected async remove(): Promise<void> {
    const template = this.selectedTemplate();
    if (!template || this.busy()) return;
    const ok = await this.confirm.confirm({
      title: this.t('admin.reactions.deleteTitle'),
      message: this.t('admin.reactions.deleteMessage', { name: template.texts.deNeutral }),
      confirmLabel: this.t('admin.reactions.delete'),
      danger: true,
    });
    if (!ok) return;
    this.busy.set(true);
    try {
      await this.api.deleteTemplate(template.id);
      this.draft.set(null);
      await this.reload();
      this.toast.show(this.t('admin.reactions.deleted'));
    } catch (error) {
      await this.fail(error);
    } finally {
      this.busy.set(false);
    }
  }

  protected dropped(occasion: ReactionOccasion, event: CdkDragDrop<unknown>): void {
    void this.move(occasion, event.previousIndex, event.currentIndex);
  }

  /** Ein Schritt per Pfeiltaste am Ziehgriff; der Fokus bleibt am Griff. */
  protected step(occasion: ReactionOccasion, index: number, delta: -1 | 1): void {
    void this.move(occasion, index, index + delta, true);
  }

  private async move(
    occasion: ReactionOccasion,
    from: number,
    to: number,
    keepFocus = false,
  ): Promise<void> {
    const list = [...this.byOccasion()[occasion]];
    if (from === to || to < 0 || to >= list.length || this.busy()) return;
    const [moved] = list.splice(from, 1);
    list.splice(to, 0, moved);
    const data = this.data();
    if (data) {
      const other = data.templates.filter((t) => t.occasion !== occasion);
      this.data.set({
        ...data,
        templates: occasion === 'started' ? [...list, ...other] : [...other, ...list],
      });
    }
    const focused = keepFocus ? (document.activeElement as HTMLElement | null) : null;
    this.busy.set(true);
    try {
      this.data.set(
        await this.api.reorder(
          occasion,
          list.map((t) => t.id),
        ),
      );
      void this.announcer.announce(
        this.t('admin.reactions.moved', {
          name: moved.texts.deNeutral,
          position: to + 1,
          count: list.length,
        }),
      );
    } catch (error) {
      await this.fail(error);
    } finally {
      this.busy.set(false);
      if (keepFocus) {
        // Nach dem Neuzeichnen den Griff der verschobenen Vorlage wieder fokussieren
        queueMicrotask(() => {
          const handles = document.querySelectorAll<HTMLElement>(
            `[data-testid="reactions-list-${occasion}"] .handle`,
          );
          (handles[to] ?? focused)?.focus();
        });
      }
    }
  }

  protected fieldOf(language: 'de' | 'en', variant: PreviewVariant): keyof ReactionTexts {
    return textField(language, variant);
  }

  protected cellLabel(language: 'de' | 'en', variant: PreviewVariant): string {
    return `${this.t('admin.reactions.languageName.' + language)}, ${this.t('admin.reactions.variant.' + variant)}`;
  }

  protected fieldName(field: keyof ReactionTexts): string {
    const language = field.startsWith('de') ? 'de' : 'en';
    const variant = field.slice(2).toLowerCase() as PreviewVariant;
    return this.cellLabel(language, variant);
  }

  protected title(report: RivalReports['open'][number]): string {
    return reportTitle(report, (key, params) => this.t(key, params));
  }

  protected origin(report: RivalReports['open'][number]): string {
    return reportOrigin(
      report,
      (key, params) => this.t(key, params),
      (value) => this.format.number(value),
    );
  }

  private async reload(): Promise<void> {
    this.data.set(await this.api.templates());
    const current = this.data()?.templates.find((t) => t.id === this.draft()?.id);
    if (current) this.select(current);
    void this.overview.load();
  }

  private async fail(error: unknown): Promise<void> {
    const problem =
      error instanceof HttpErrorResponse ? ((error.error ?? {}) as Record<string, unknown>) : {};
    if (typeof problem['field'] === 'string' && problem['field'] in EMPTY_TEXTS) {
      this.invalid.set(problem['field'] as keyof ReactionTexts);
      return;
    }
    const key = typeof problem['errorKey'] === 'string' ? problem['errorKey'] : null;
    if (
      error instanceof HttpErrorResponse &&
      error.status === 409 &&
      !key?.startsWith('error.rival.')
    ) {
      this.toast.show(this.t('admin.reactions.conflict'));
    } else {
      this.toast.show(key ? this.t(key) : this.t('admin.reactions.saveFailed'));
    }
    try {
      this.data.set(await this.api.templates());
    } catch {
      // Stand bleibt; „Aktualisieren“ lädt neu
    }
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

const TEXT_KEYS = Object.keys(EMPTY_TEXTS) as (keyof ReactionTexts)[];

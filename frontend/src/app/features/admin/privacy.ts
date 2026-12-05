import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { DatePipe } from '../../core/format/format.pipes';
import { MarkdownView } from '../../shared/markdown/markdown-view';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented } from '../../shared/ui/form/segmented';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminApi, AdminPrivacyNotice } from './admin-api';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';

type NoticeState = 'draft' | 'current' | 'replaced';

interface NoticeRow {
  readonly notice: AdminPrivacyNotice;
  readonly noticeVersion: number;
  readonly state: NoticeState;
  readonly validFrom: string | null;
}

/**
 * Datenschutzhinweise pflegen (FA-ADM-03, #45): neue Fassung als Entwurf anlegen (vorbelegt mit der aktuellen),
 * Texte auf Deutsch und Englisch als Markdown bearbeiten, Vorschau, aktivieren mit Rückfrage. Aktivierte
 * Fassungen sind unveränderlich; das prüft auch der Server.
 */
@Component({
  selector: 'gp-admin-privacy',
  imports: [
    AdminPage,
    Button,
    Card,
    DataCell,
    DataTable,
    DatePipe,
    Field,
    Input,
    MarkdownView,
    Segmented,
    TranslatePipe,
  ],
  template: `
    <gp-admin-page
      [title]="'admin.privacy.title' | translate"
      [description]="'admin.privacy.description' | translate"
    >
      <button
        gpButton
        type="button"
        gpAdminActions
        [disabled]="hasDraft() || busy() || !loaded()"
        (click)="createDraft()"
      >
        {{ 'admin.privacy.new' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }
      @if (hasDraft()) {
        <p class="hint">{{ 'admin.privacy.draftExists' | translate }}</p>
      }

      <gp-data-table
        [caption]="'admin.privacy.versions' | translate"
        [columns]="[
          { key: 'noticeVersion', label: 'admin.privacy.version' | translate, numeric: true },
          { key: 'state', label: 'admin.privacy.state' | translate },
          { key: 'validFrom', label: 'admin.privacy.validFrom' | translate },
        ]"
        [rows]="rows()"
        [rowKey]="key"
        selectable
        [selectedKey]="selectedId()"
        (rowSelect)="select($event.notice)"
      >
        <ng-template gpCell="state" let-row>
          {{ 'admin.privacy.states.' + row.state | translate }}
        </ng-template>
        <ng-template gpCell="validFrom" let-row>
          {{ row.validFrom ? (row.validFrom | gpDate: 'year') : '–' }}
        </ng-template>
      </gp-data-table>

      @if (selected(); as notice) {
        <gp-card class="detail">
          <h3 class="detail-title">
            {{ 'admin.privacy.detailTitle' | translate: { version: notice.noticeVersion } }}
          </h3>
          @if (notice.validFrom === null) {
            <gp-field
              [label]="'admin.privacy.textDe' | translate"
              [hint]="'admin.privacy.markdownHint' | translate"
            >
              <textarea
                gpInput
                rows="12"
                [value]="textDe()"
                (input)="textDe.set($any($event.target).value)"
              ></textarea>
            </gp-field>
            <gp-field
              [label]="'admin.privacy.textEn' | translate"
              [hint]="'admin.privacy.markdownHint' | translate"
            >
              <textarea
                gpInput
                rows="12"
                [value]="textEn()"
                (input)="textEn.set($any($event.target).value)"
              ></textarea>
            </gp-field>
            <div class="buttons">
              <button gpButton="secondary" type="button" [disabled]="!canSave()" (click)="save()">
                {{ 'admin.privacy.save' | translate }}
              </button>
              <button
                gpButton
                type="button"
                [disabled]="busy() || dirty()"
                (click)="activate(notice)"
              >
                {{ 'admin.privacy.activate' | translate }}
              </button>
            </div>
            @if (dirty()) {
              <p class="hint">{{ 'admin.privacy.saveFirst' | translate }}</p>
            }
          } @else {
            <p class="hint">{{ 'admin.privacy.locked' | translate }}</p>
          }

          <section class="preview" [attr.aria-label]="'admin.privacy.preview' | translate">
            <gp-segmented
              [label]="'admin.privacy.previewLanguage' | translate"
              [options]="languages()"
              [value]="previewLanguage()"
              (valueChange)="previewLanguage.set($event === 'en' ? 'en' : 'de')"
            />
            <gp-markdown class="markdown" [source]="previewText()" headingLevel="4" />
          </section>
        </gp-card>
      }
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .detail {
      display: grid;
      gap: var(--gp-space-4);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .preview {
      display: grid;
      gap: var(--gp-space-3);
      padding-top: var(--gp-space-4);
      border-top: 1px solid var(--gp-color-outline);
    }

    textarea {
      font-family: var(--gp-font-numeric);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminPrivacy {
  private readonly api = inject(AdminApi);
  private readonly store = inject(AdminOverviewStore);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly notices = signal<AdminPrivacyNotice[]>([]);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  protected readonly selectedId = signal<string | null>(null);
  protected readonly textDe = signal('');
  protected readonly textEn = signal('');
  protected readonly previewLanguage = signal<'de' | 'en'>('de');
  protected readonly key = (row: NoticeRow) => row.notice.id;

  protected readonly languages = computed(() => [
    { value: 'de', label: this.translate.instant('admin.privacy.german') as string },
    { value: 'en', label: this.translate.instant('admin.privacy.english') as string },
  ]);

  protected readonly rows = computed<NoticeRow[]>(() => {
    // Neueste zuerst (Server); die aktuelle ist die erste aktivierte
    const currentId = this.notices().find((notice) => notice.validFrom !== null)?.id;
    return this.notices().map((notice) => ({
      notice,
      noticeVersion: notice.noticeVersion,
      state: notice.validFrom === null ? 'draft' : notice.id === currentId ? 'current' : 'replaced',
      validFrom: notice.validFrom,
    }));
  });

  protected readonly hasDraft = computed(() =>
    this.notices().some((notice) => notice.validFrom === null),
  );
  protected readonly selected = computed(
    () => this.notices().find((notice) => notice.id === this.selectedId()) ?? null,
  );
  protected readonly dirty = computed(() => {
    const notice = this.selected();
    return notice !== null && (notice.textDe !== this.textDe() || notice.textEn !== this.textEn());
  });
  protected readonly canSave = computed(
    () => this.dirty() && !this.busy() && !!this.textDe().trim() && !!this.textEn().trim(),
  );
  protected readonly previewText = computed(() => {
    const notice = this.selected();
    if (!notice) return '';
    if (notice.validFrom === null)
      return this.previewLanguage() === 'en' ? this.textEn() : this.textDe();
    return this.previewLanguage() === 'en' ? notice.textEn : notice.textDe;
  });

  constructor() {
    void this.load();
  }

  protected select(notice: AdminPrivacyNotice): void {
    this.selectedId.set(notice.id);
    this.textDe.set(notice.textDe);
    this.textEn.set(notice.textEn);
  }

  protected async createDraft(): Promise<void> {
    const current = this.notices().find((notice) => notice.validFrom !== null);
    await this.run(async () => {
      const draft = await this.api.createPrivacyDraft(
        current?.textDe ?? '# ',
        current?.textEn ?? '# ',
      );
      await this.load();
      this.select(draft);
      this.toast('admin.privacy.created');
    });
  }

  protected async save(): Promise<void> {
    const notice = this.selected();
    if (!notice || !this.canSave()) return;
    await this.run(async () => {
      const saved = await this.api.changePrivacyDraft(notice, this.textDe(), this.textEn());
      this.notices.update((list) => list.map((item) => (item.id === saved.id ? saved : item)));
      this.select(saved);
      this.toast('admin.privacy.saved');
    });
  }

  protected async activate(notice: AdminPrivacyNotice): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.privacy.activateTitle', {
        version: notice.noticeVersion,
      }) as string,
      message: this.translate.instant('admin.privacy.activateMessage') as string,
      confirmLabel: this.translate.instant('admin.privacy.activate') as string,
    });
    if (!ok) return;
    await this.run(async () => {
      const activated = await this.api.activatePrivacyNotice(notice.id);
      await this.load();
      this.select(activated);
      this.toast('admin.privacy.activated');
    });
  }

  private async load(): Promise<void> {
    try {
      this.notices.set(await this.api.privacyNotices());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
    void this.store.load();
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      const key =
        error instanceof HttpErrorResponse
          ? (error.error as { errorKey?: string } | null)?.errorKey
          : null;
      this.toast(key ?? 'admin.privacy.failed');
      await this.load();
    } finally {
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}

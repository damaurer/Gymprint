import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { errorKeyOf } from '../../core/invitations/invitation';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminApi, type DescriptionLanguage, type DescriptionReviewItem } from './admin-api';
import { DescriptionEditData, DescriptionEditSheet } from './description-edit-sheet';

/** So viele Einträge auf einmal; „Mehr anzeigen“ lädt nach. */
const PAGE = 20;

const LANGUAGES: readonly DescriptionLanguage[] = ['de', 'en'];

/**
 * Prüfliste „Beschreibungen“ (#104, E-56, ADR 0077, Artboard `Admin`): automatisch übersetzte oder verfasste Texte des
 * Grundbestands und fehlende Sprachen, häufig verwendete zuerst. Je Sprache Original und Übersetzung nebeneinander mit
 * „Freigeben“, „Bearbeiten“ und „Verwerfen“ (dann gilt wieder der Text der anderen Sprache bzw. keiner). Wirkt sofort
 * und über die Bibliotheksversion auf allen Geräten. Nur online.
 */
@Component({
  selector: 'gp-admin-description-review',
  imports: [Button, Card, TranslatePipe],
  template: `
    <section class="section" aria-labelledby="description-review-title">
      <h3 id="description-review-title" class="heading">
        {{ 'admin.descriptions.title' | translate }}
        @if (loaded()) {
          <span class="count">({{ total() }})</span>
        }
      </h3>
      <p class="hint">{{ 'admin.descriptions.description' | translate }}</p>
      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }
      <ul class="list" role="list" [attr.aria-label]="'admin.descriptions.list' | translate">
        @for (item of shown(); track item.exercise.id) {
          <li>
            <gp-card class="entry" data-testid="description-item">
              <h4 class="name">{{ name(item) }}</h4>
              <p class="meta">
                @if (item.uses > 0) {
                  {{ 'admin.review.uses' | translate: { count: item.uses } }}
                } @else {
                  {{ 'admin.review.unused' | translate }}
                }
                @if (item.gap) {
                  · {{ 'admin.descriptions.gap.' + item.gap | translate }}
                }
              </p>
              <div class="texts">
                @for (language of languages; track language) {
                  <div class="text" [attr.data-testid]="'description-' + language">
                    <p class="label">
                      {{ 'admin.descriptions.language.' + language | translate }} ·
                      {{ originLabel(item, language) | translate }}
                    </p>
                    @if (textOf(item, language); as text) {
                      <p class="body" [attr.lang]="language">{{ text }}</p>
                    } @else {
                      <p class="body missing">{{ 'admin.descriptions.none' | translate }}</p>
                    }
                    @if (open(item, language)) {
                      <div class="buttons">
                        @if (item.unreviewed.includes(language)) {
                          <button
                            gpButton
                            type="button"
                            [disabled]="busy()"
                            (click)="approve(item, language)"
                          >
                            {{ 'admin.descriptions.approve' | translate }}
                          </button>
                        }
                        <button
                          gpButton="secondary"
                          type="button"
                          [disabled]="busy()"
                          (click)="edit(item, language)"
                        >
                          {{
                            (item.missing.includes(language)
                              ? 'admin.descriptions.write'
                              : 'admin.descriptions.edit'
                            ) | translate
                          }}
                        </button>
                        @if (item.unreviewed.includes(language)) {
                          <button
                            gpButton="danger"
                            type="button"
                            [disabled]="busy()"
                            (click)="discard(item, language)"
                          >
                            {{ 'admin.descriptions.discard' | translate }}
                          </button>
                        }
                      </div>
                    }
                  </div>
                }
              </div>
            </gp-card>
          </li>
        }
      </ul>
      @if (loaded() && items().length === 0) {
        <p class="hint" role="status">{{ 'admin.descriptions.empty' | translate }}</p>
      }
      @if (items().length > shown().length) {
        <button gpButton="secondary" type="button" (click)="limit.set(limit() + page)">
          {{ 'admin.descriptions.more' | translate }}
        </button>
      }
    </section>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .section {
      display: grid;
      gap: var(--gp-space-3);
    }

    .heading {
      font: var(--gp-text-title-s);
    }

    .count,
    .hint,
    .meta,
    .label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .list {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .entry {
      display: grid;
      gap: var(--gp-space-2);
    }

    .name {
      font: var(--gp-text-title-s);
    }

    .texts {
      display: grid;
      gap: var(--gp-space-3);
      grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
    }

    .text {
      display: grid;
      align-content: start;
      gap: var(--gp-space-2);
    }

    .body {
      white-space: pre-line;
      font: var(--gp-text-body-s);
    }

    .missing {
      color: var(--gp-color-text-muted);
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminDescriptionReview {
  private readonly api = inject(AdminApi);
  private readonly library = inject(ExerciseLibraryService);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly lang = inject(PreferencesService).language;

  protected readonly languages = LANGUAGES;
  protected readonly page = PAGE;
  protected readonly items = signal<readonly DescriptionReviewItem[]>([]);
  protected readonly total = signal(0);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  protected readonly limit = signal(PAGE);
  protected readonly shown = computed(() => this.items().slice(0, this.limit()));

  constructor() {
    void this.load();
  }

  protected name(item: DescriptionReviewItem): string {
    return this.lang() === 'de' ? item.exercise.nameDe : item.exercise.nameEn;
  }

  protected textOf(item: DescriptionReviewItem, language: DescriptionLanguage): string | null {
    const text = language === 'de' ? item.exercise.descriptionDe : item.exercise.descriptionEn;
    return text?.trim() || null;
  }

  protected open(item: DescriptionReviewItem, language: DescriptionLanguage): boolean {
    return item.unreviewed.includes(language) || item.missing.includes(language);
  }

  /** Herkunft des Textes als Übersetzungsschlüssel. */
  protected originLabel(item: DescriptionReviewItem, language: DescriptionLanguage): string {
    if (!this.textOf(item, language)) return 'admin.descriptions.origin.missing';
    const origin =
      language === 'de' ? item.exercise.descriptionDeOrigin : item.exercise.descriptionEnOrigin;
    const reviewed =
      language === 'de' ? item.exercise.descriptionDeReviewed : item.exercise.descriptionEnReviewed;
    if (reviewed) return 'admin.descriptions.origin.reviewed';
    return `admin.descriptions.origin.${origin ?? 'source'}`;
  }

  protected async approve(
    item: DescriptionReviewItem,
    language: DescriptionLanguage,
  ): Promise<void> {
    await this.run(async () => {
      await this.api.descriptionAction(item, language, 'approve');
      this.toast('admin.descriptions.approved');
    });
  }

  protected async edit(item: DescriptionReviewItem, language: DescriptionLanguage): Promise<void> {
    const text = await this.sheets.open<string, DescriptionEditData>(DescriptionEditSheet, {
      label: this.translate.instant(`admin.descriptions.editTitle.${language}`, {
        name: this.name(item),
      }) as string,
      data: {
        name: this.name(item),
        language,
        text: this.textOf(item, language),
        original: this.textOf(item, language === 'de' ? 'en' : 'de'),
      },
    }).result;
    if (!text) return;
    await this.run(async () => {
      await this.api.editDescription(item, language, text);
      this.toast('admin.descriptions.saved');
    });
  }

  protected async discard(
    item: DescriptionReviewItem,
    language: DescriptionLanguage,
  ): Promise<void> {
    const ok = await this.confirm.confirm({
      title: this.translate.instant('admin.descriptions.discardTitle') as string,
      message: this.translate.instant(`admin.descriptions.discardMessage.${language}`, {
        name: this.name(item),
      }) as string,
      confirmLabel: this.translate.instant('admin.descriptions.discard') as string,
      danger: true,
    });
    if (!ok) return;
    await this.run(async () => {
      await this.api.descriptionAction(item, language, 'discard');
      this.toast('admin.descriptions.discarded');
    });
  }

  protected async load(): Promise<void> {
    try {
      const review = await this.api.descriptionReview();
      this.items.set(review.items);
      this.total.set(review.total);
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  /** Nach jeder Aktion: Liste neu, Spiegel der Bibliothek abgleichen (wirkt so auf allen Geräten). */
  private async run(action: () => Promise<void>): Promise<void> {
    this.busy.set(true);
    try {
      await action();
    } catch (error) {
      this.toast(errorKeyOf(error, 'admin.review.failed'));
    } finally {
      await this.load();
      void this.library.refresh({ force: true });
      this.busy.set(false);
    }
  }

  private toast(key: string): void {
    this.toasts.show(this.translate.instant(key) as string);
  }
}

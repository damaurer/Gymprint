import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { FormatService } from '../../core/format/format.service';
import type { VersionHistoryEntry } from '../../core/program/program';
import { ProgramService, type RevertError } from '../../core/program/program.service';
import type { ProposalChangeRecord } from '../../core/program/proposal-review';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';

/**
 * Versionsverlauf `/program/history` (#110, FA-PROG-18, docs/03 A9a.6, Benutzerhandbuch 5.5): alle Versionen des
 * Programms mit Nummer, gültig von bis, Herkunft und Anlass; die gewählte zeigt Erklärung, Änderungen (Lesefassung der
 * Karten aus `Planvorschlag`) und Tage. Alles aus dem Spiegel, also auch offline. „Zu dieser Version zurückkehren“
 * geht nur online und nennt vorher die Folgen. Smartphone: Liste, darunter die gewählte Version; ab Desktop Liste und
 * Version nebeneinander (Klärung #23 Punkt 7: ohne eigenes Artboard).
 */
@Component({
  selector: 'gp-program-history',
  imports: [Button, Card, EmptyState, Icon, OnlineOnly, RouterLink, Skeleton, TranslatePipe],
  template: `
    @if (history(); as entries) {
      @if (entries.length === 0) {
        <gp-empty-state
          icon="swap"
          [title]="'program.history.emptyTitle' | translate"
          [text]="'program.history.emptyText' | translate"
        >
          <a gpButton="secondary" routerLink="/program">{{ 'program.history.back' | translate }}</a>
        </gp-empty-state>
      } @else {
        <section class="page" data-testid="program-history-page">
          <h2 class="title">{{ 'program.history.title' | translate }}</h2>
          <div class="layout">
            <ol
              class="list"
              role="list"
              [attr.aria-label]="'program.history.listLabel' | translate"
            >
              @for (entry of entries; track entry.version.id) {
                <li>
                  <button
                    type="button"
                    class="entry"
                    data-testid="program-history-entry"
                    [attr.aria-current]="
                      selected()?.version?.id === entry.version.id ? 'true' : null
                    "
                    (click)="select(entry.version.id)"
                  >
                    <span class="entry-head">
                      <span class="number gp-num">{{
                        'program.history.number' | translate: { number: entry.version.number }
                      }}</span>
                      @if (entry.active) {
                        <span class="badge" data-testid="program-history-active">{{
                          'program.history.active' | translate
                        }}</span>
                      }
                    </span>
                    <span class="range gp-num">{{ range(entry) }}</span>
                    <span class="origin">
                      <gp-icon [name]="originIcon(entry)" />
                      {{ originText(entry) }}
                    </span>
                  </button>
                </li>
              }
            </ol>

            @if (selected(); as entry) {
              <article
                class="detail"
                data-testid="program-history-detail"
                [attr.aria-labelledby]="'version-' + entry.version.id"
              >
                <gp-card class="summary">
                  <h3 class="detail-title" [id]="'version-' + entry.version.id">
                    {{ 'program.history.number' | translate: { number: entry.version.number } }}
                  </h3>
                  <p class="meta gp-num">{{ range(entry) }} · {{ originText(entry) }}</p>
                  @if (entry.version.explanation; as explanation) {
                    <p class="explanation" data-testid="program-history-explanation">
                      {{ explanation }}
                    </p>
                  }
                  @if (entry.version.revertReport; as report) {
                    <p class="meta" data-testid="program-history-report">
                      {{ 'program.history.report.applied' | translate: { count: report.applied } }}
                    </p>
                    @if (report.notApplied.length > 0) {
                      <p class="meta">{{ 'program.history.report.notApplied' | translate }}</p>
                      <ul class="plain" role="list">
                        @for (item of report.notApplied; track $index) {
                          <li>{{ notAppliedText(item) }}</li>
                        }
                      </ul>
                    }
                  }
                </gp-card>

                @if (changes().length > 0) {
                  <h4 class="section-title">{{ 'program.history.changes' | translate }}</h4>
                  <ul class="changes" role="list">
                    @for (change of changes(); track change.id) {
                      <li>
                        <gp-card class="change" data-testid="program-history-change">
                          <p class="kind">
                            {{ 'programProposal.review.kindOf.' + change.kind | translate }}
                            @if (change.dayLabel) {
                              · {{ change.dayLabel }}
                            }
                          </p>
                          <p class="compare">
                            @if (change.oldExerciseId) {
                              <span>{{ name(change.oldExerciseId) }}</span>
                            }
                            @if (change.oldExerciseId && change.newExerciseId) {
                              <gp-icon name="arrow-right" />
                            }
                            @if (
                              change.newExerciseId && change.newExerciseId !== change.oldExerciseId
                            ) {
                              <span>{{ name(change.newExerciseId) }}</span>
                            }
                          </p>
                          <p class="reason">
                            {{ 'programProposal.reason.' + change.reason | translate }} ·
                            {{ 'program.history.decision.' + change.decision | translate }}
                          </p>
                          @if (change.explanation) {
                            <p class="why">{{ change.explanation }}</p>
                          }
                        </gp-card>
                      </li>
                    }
                  </ul>
                }

                @if (entry.version.days.length > 0) {
                  <h4 class="section-title">{{ 'program.history.days' | translate }}</h4>
                  <ul class="days" role="list">
                    @for (day of entry.version.days; track $index) {
                      <li>
                        <gp-card class="day">
                          <p class="day-title">{{ day.label }}</p>
                          <p class="meta">{{ dayExercises(day.exercises) }}</p>
                        </gp-card>
                      </li>
                    }
                  </ul>
                }

                @if (!entry.active) {
                  <div class="actions">
                    <button
                      gpButton="secondary"
                      type="button"
                      gpOnlineOnly
                      data-testid="program-history-revert"
                      [attr.aria-disabled]="busy() || !entry.version.restorable ? 'true' : null"
                      (click)="revert(entry)"
                    >
                      {{ 'program.history.revert' | translate }}
                    </button>
                    @if (!entry.version.restorable) {
                      <p class="meta">{{ 'program.history.notRestorable' | translate }}</p>
                    }
                  </div>
                }
              </article>
            }
          </div>
        </section>
      }
    } @else {
      <gp-skeleton shape="card" />
    }
  `,
  styles: `
    @use 'breakpoints' as bp;

    .page {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .layout {
      display: grid;
      gap: var(--gp-space-4);

      @include bp.from(bp.$xlarge) {
        grid-template-columns: minmax(16rem, 1fr) minmax(0, 2fr);
        align-items: start;
      }
    }

    .list,
    .changes,
    .days,
    .plain {
      display: grid;
      gap: var(--gp-space-2);
      list-style: none;
      margin: 0;
      padding: 0;
    }

    .entry {
      display: grid;
      gap: var(--gp-space-1);
      inline-size: 100%;
      min-block-size: var(--gp-touch-min);
      padding: var(--gp-space-3);
      text-align: start;
      color: var(--gp-color-text);
      background: var(--gp-color-surface);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      cursor: pointer;
    }

    .entry[aria-current='true'] {
      border-color: var(--gp-color-action);
    }

    .entry-head {
      display: flex;
      gap: var(--gp-space-2);
      align-items: center;
    }

    .number,
    .detail-title,
    .day-title {
      font: var(--gp-text-title-m);
    }

    .badge {
      font: var(--gp-text-label);
      color: var(--gp-color-action-text);
    }

    .range,
    .origin,
    .meta,
    .reason,
    .kind {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }

    .origin,
    .compare {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-1);
      align-items: center;
    }

    .detail,
    .summary,
    .change,
    .day {
      display: grid;
      gap: var(--gp-space-2);
    }

    .section-title {
      font: var(--gp-text-title-m);
    }

    .explanation,
    .why {
      white-space: pre-line;
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProgramHistory {
  private readonly programs = inject(ProgramService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly confirmService = inject(ConfirmService);
  private readonly toast = inject(ToastService);

  protected readonly history = this.programs.history;
  protected readonly busy = signal(false);
  private readonly chosen = signal<string | null>(null);

  /** Gewählte Version; ohne Wahl die aktive (oder die neueste). */
  protected readonly selected = computed<VersionHistoryEntry | null>(() => {
    const entries = this.history() ?? [];
    const id = this.chosen();
    return (
      entries.find((e) => e.version.id === id) ??
      entries.find((e) => e.active) ??
      entries[0] ??
      null
    );
  });

  /** Übernommene und behaltene Änderungen des Vorschlags, aus dem die Version entstand. */
  protected readonly changes = computed<ProposalChangeRecord[]>(() =>
    this.programs.changesOf(this.selected()?.version.proposalId ?? null),
  );

  private readonly names = computed(() => {
    const map = new Map<string, string>();
    const german = this.format.language() === 'de';
    for (const exercise of this.library.exercises() ?? [])
      map.set(exercise.id, (german ? exercise.nameDe : exercise.nameEn) || exercise.nameDe);
    return map;
  });

  protected select(id: string): void {
    this.chosen.set(id);
  }

  protected name(exerciseId: string | null): string {
    if (!exerciseId) return '';
    return this.names().get(exerciseId) ?? this.t('programProposal.review.unknownExercise');
  }

  protected range(entry: VersionHistoryEntry): string {
    const from = this.format.date(entry.version.validFrom);
    return entry.validTo
      ? this.t('program.history.range', { from, to: this.format.date(entry.validTo) })
      : this.t('program.history.since', { from });
  }

  protected originIcon(entry: VersionHistoryEntry): 'swap' | 'sparkle' | 'edit' {
    if (entry.version.origin === 'reverted') return 'swap';
    return entry.version.origin === 'manual' ? 'edit' : 'sparkle';
  }

  /** Herkunft und Anlass, z. B. „Trainer · Stagnation“ oder „Rückkehr zu Version 2“. */
  protected originText(entry: VersionHistoryEntry): string {
    if (entry.version.origin === 'reverted')
      return this.t('program.history.origin.reverted', { number: entry.revertedToNumber ?? '?' });
    const origin = this.t('program.history.origin.' + entry.version.origin);
    const cause = entry.triggerRule ?? entry.trigger;
    if (!cause) return origin;
    const key = 'program.history.cause.' + cause;
    const text = this.t(key);
    return text === key ? origin : `${origin} · ${text}`;
  }

  protected notAppliedText(item: {
    exerciseId: string | null;
    dayLabel: string | null;
    reason: string;
  }): string {
    return this.t('program.history.report.reason.' + item.reason, {
      exercise: this.name(item.exerciseId),
      day: item.dayLabel ?? '',
    });
  }

  protected dayExercises(exercises: readonly { exerciseId: string; sets: number }[]): string {
    return exercises.map((e) => this.name(e.exerciseId)).join(', ');
  }

  /** Folgen nennen, bestätigen lassen, zurückkehren (FA-PROG-18). */
  protected async revert(entry: VersionHistoryEntry): Promise<void> {
    if (this.busy() || !entry.version.restorable) return;
    this.busy.set(true);
    try {
      const preview = await this.programs.revertPreview(entry.version.id);
      if ('error' in preview) {
        this.fail(preview.error);
        return;
      }
      const parts = [
        this.t(
          preview.changedExercises === 1
            ? 'program.history.confirm.changedOne'
            : 'program.history.confirm.changed',
          { count: preview.changedExercises },
        ),
      ];
      if (preview.applied > 0)
        parts.push(this.t('program.history.confirm.applied', { count: preview.applied }));
      if (preview.notApplied.length > 0)
        parts.push(
          this.t('program.history.confirm.notApplied', { count: preview.notApplied.length }),
        );
      parts.push(this.t('program.history.confirm.workout'));
      this.busy.set(false);
      const confirmed = await this.confirmService.confirm({
        title: this.t('program.history.confirm.title', { number: entry.version.number }),
        message: parts.join(' '),
        confirmLabel: this.t('program.history.confirm.confirm'),
      });
      if (!confirmed) return;
      this.busy.set(true);
      const result = await this.programs.revertTo(entry.version.id);
      if (!result.ok) {
        this.fail(result.error);
        return;
      }
      this.toast.show(
        this.t(result.notApplied > 0 ? 'program.history.doneWithNotes' : 'program.history.done', {
          number: entry.version.number,
          count: result.notApplied,
        }),
      );
      this.chosen.set(null);
    } finally {
      this.busy.set(false);
    }
  }

  private fail(error: RevertError): void {
    this.toast.show(this.t('program.history.error.' + error));
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

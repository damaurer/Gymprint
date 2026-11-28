import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import {
  groupByDay,
  type RivalHistoryEntry,
  type RivalReactionLine,
} from '../../core/rivals/rival-overview';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import { reactionLabel } from '../../core/rivals/rival-reactions';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';

/**
 * Verlauf des Kontrahenten-Modus (docs/04 §5.21 Punkt 3 und 4): nach Tagen gruppiert, je Zeile Symbol des Anlasses
 * (Startflagge, Pokal), Text, Uhrzeit, darunter die Reaktionen („Du: Viel Erfolg!“ · „Sam: Respekt!“). Fremde
 * Mitteilungen ohne eigene Reaktion tragen „Reagieren“; eigene stehen rechtsbündig und schwächer getönt mit den
 * Reaktionen der Kontrahenten. Die eigene Reaktion folgt dem lokalen Stand (offline gewählt).
 */
@Component({
  selector: 'gp-rival-history',
  imports: [Button, Icon, TranslatePipe],
  template: `
    @for (day of days(); track day.key) {
      <section class="day" [attr.aria-labelledby]="'day-' + day.key">
        <h3 class="day-title" [id]="'day-' + day.key">
          @switch (day.label) {
            @case ('today') {
              {{ 'rivals.history.today' | translate }}
            }
            @case ('yesterday') {
              {{ 'rivals.history.yesterday' | translate }}
            }
            @default {
              {{ format.date(day.date, 'long') }}
            }
          }
        </h3>
        <ul class="entries" role="list">
          @for (entry of day.entries; track entry.id) {
            <li
              class="entry"
              [class.own]="entry.own"
              [class.highlight]="isHighlighted(entry)"
              [attr.aria-current]="isHighlighted(entry) ? 'true' : null"
              [attr.data-kind]="entry.kind"
              data-testid="rival-history-entry"
            >
              @if (!entry.own) {
                <span class="kind" [class.record]="entry.kind === 'record'">
                  <gp-icon [name]="entry.kind === 'record' ? 'trophy' : 'flag'" />
                </span>
              }
              <div class="body">
                <p class="text">
                  <span class="gp-sr-only">{{
                    (entry.kind === 'record'
                      ? 'rivals.history.kindRecord'
                      : 'rivals.history.kindStarted'
                    ) | translate
                  }}</span>
                  @if (entry.own) {
                    {{ entry.text }}
                  } @else {
                    <strong>{{ entry.sender }}</strong> {{ entry.text }}
                  }
                </p>
                @if (lines(entry); as list) {
                  @if (list.length) {
                    <p class="reactions" data-testid="rival-history-reactions">
                      @for (line of list; track line.id; let last = $last) {
                        <span>{{ line.label }}</span>
                        @if (!last) {
                          <span aria-hidden="true"> · </span>
                        }
                      }
                    </p>
                  }
                }
              </div>
              <time class="time" [attr.datetime]="entry.occurredAt">{{
                format.date(entry.occurredAt, 'time')
              }}</time>
              @if (!entry.own && !ownReaction(entry)) {
                <button
                  gpButton="secondary"
                  type="button"
                  class="react"
                  [disabled]="!canReact()"
                  [attr.aria-label]="'rivals.history.reactTo' | translate: { name: entry.sender }"
                  data-testid="rival-react"
                  (click)="react.emit(entry.id)"
                >
                  {{ 'rivals.history.react' | translate }}
                </button>
              } @else if (!entry.own) {
                <button
                  gpButton="icon"
                  type="button"
                  class="react change"
                  [disabled]="!canReact()"
                  [attr.aria-label]="
                    'rivals.history.changeReaction' | translate: { name: entry.sender }
                  "
                  data-testid="rival-react-change"
                  (click)="react.emit(entry.id)"
                >
                  <gp-icon name="edit" />
                </button>
              }
            </li>
          }
        </ul>
      </section>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }
    .day {
      display: grid;
      gap: var(--gp-space-2);
    }
    .day-title {
      margin: 0;
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--gp-color-text-secondary);
    }
    .entries {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: var(--gp-space-2);
    }
    .entry {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr) auto;
      grid-template-areas: 'kind body time' 'kind body react';
      column-gap: var(--gp-space-3);
      row-gap: var(--gp-space-1);
      align-items: start;
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      border: 1px solid var(--gp-color-outline);
    }
    .entry.own {
      grid-template-columns: minmax(0, 1fr) auto;
      grid-template-areas: 'body time';
      margin-inline-start: var(--gp-space-8);
      background: transparent;
      text-align: end;
      color: var(--gp-color-text-secondary);
    }
    .entry.highlight {
      border-color: var(--gp-color-action);
    }
    .kind {
      grid-area: kind;
      display: grid;
      place-items: center;
      width: 36px;
      height: 36px;
      border-radius: var(--gp-radius-m);
      background: color-mix(in srgb, var(--gp-color-action) 16%, var(--gp-color-surface));
      color: var(--gp-color-action-text);
    }
    .kind.record {
      background: color-mix(in srgb, var(--gp-color-notice) 16%, var(--gp-color-surface));
      color: var(--gp-color-notice-text);
    }
    .body {
      grid-area: body;
      min-width: 0;
    }
    .text {
      margin: 0;
    }
    .reactions {
      margin: var(--gp-space-1) 0 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .time {
      grid-area: time;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .react {
      grid-area: react;
      justify-self: end;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalHistory {
  readonly entries = input.required<readonly RivalHistoryEntry[]>();
  /** ID einer Mitteilung oder Reaktion aus dem Push (`?event=`, `?reaction=`). */
  readonly highlighted = input<string | null>(null);
  /** Reagieren gesperrt, solange der Modus pausiert ist (FA-RIVAL-20). */
  readonly canReact = input(true);
  readonly react = output<string>();

  protected readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly reactions = inject(RivalReactionService);

  protected readonly days = computed(() => groupByDay(this.entries(), new Date()));

  protected isHighlighted(entry: RivalHistoryEntry): boolean {
    const id = this.highlighted();
    return !!id && (entry.id === id || entry.reactions.some((line) => line.id === id));
  }

  /** Eigene Reaktion: lokaler Stand vor dem Stand des Servers. */
  protected ownReaction(entry: RivalHistoryEntry): string | null {
    const chosen = this.reactions.chosen();
    if (!chosen.has(entry.id)) {
      const own = entry.reactions.find((line) => line.own);
      return own ? reactionLabel(own) : null;
    }
    const templateId = chosen.get(entry.id);
    // Hier zurückgenommen (auch offline): nicht mehr die Reaktion aus dem letzten Laden zeigen
    if (!templateId) return null;
    const option = entry.options.find((candidate) => candidate.templateId === templateId);
    if (option) return reactionLabel(option);
    const own = entry.reactions.find((line) => line.own);
    return own ? reactionLabel(own) : this.translate.instant('rivals.history.reacted');
  }

  /** Reaktionszeile: „Du: …“ zuerst, dann die der Kontrahenten mit Vornamen. */
  protected lines(entry: RivalHistoryEntry): { id: string; label: string }[] {
    const you = this.translate.instant('rivals.history.you');
    const result: { id: string; label: string }[] = [];
    if (!entry.own) {
      const own = this.ownReaction(entry);
      if (own) result.push({ id: 'own', label: `${you}: ${own}` });
      return result;
    }
    for (const line of entry.reactions) result.push({ id: line.id, label: label(line) });
    return result;
  }
}

function label(line: RivalReactionLine): string {
  const first = (line.name ?? '').trim().split(/\s+/)[0] ?? '';
  return `${first}: ${reactionLabel(line)}`;
}

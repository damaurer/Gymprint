import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { CoachService, type CoachConversation } from '../../core/coach/coach.service';
import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

/**
 * Chat-Historie des KI-Trainers (ADR 0123): frühere Konversationen öffnen und weiterführen, einzeln oder alle löschen,
 * einen neuen Chat beginnen. Lesen geht auch offline (Spiegel), Löschen nur online. Schließt mit `true`, wenn der Chat
 * eine andere Konversation zeigt.
 */
@Component({
  selector: 'gp-coach-history-sheet',
  imports: [Button, Icon, TranslatePipe],
  template: `
    <h2 class="title">{{ 'coach.historySheet.title' | translate }}</h2>
    <button gpButton="secondary" type="button" class="new" (click)="startNew()">
      <gp-icon name="new-chat" />
      {{ 'coach.newChat' | translate }}
    </button>
    @if (history().length === 0) {
      <p class="lead" data-testid="coach-history-empty">
        {{ 'coach.historySheet.empty' | translate }}
      </p>
    } @else {
      @if (!online()) {
        <p class="lead">{{ 'coach.historySheet.offline' | translate }}</p>
      }
      <ul class="entries" role="list" data-testid="coach-history">
        @for (entry of history(); track entry.id) {
          <li class="entry" [class.current]="entry.id === coach.conversationId()">
            <button
              type="button"
              class="open"
              [attr.aria-current]="entry.id === coach.conversationId() ? 'true' : null"
              (click)="open(entry)"
            >
              <span class="name">{{ titleOf(entry) }}</span>
              <span class="meta">
                {{ format.relative(entry.lastActivityAt) }} ·
                {{ 'coach.historySheet.messages' | translate: { count: entry.messageCount } }}
              </span>
            </button>
            <button
              gpButton="icon"
              type="button"
              class="delete"
              [disabled]="!online() || busy()"
              [attr.aria-label]="'coach.historySheet.delete' | translate: { title: titleOf(entry) }"
              (click)="remove(entry)"
            >
              <gp-icon name="trash" />
            </button>
          </li>
        }
      </ul>
      <button
        gpButton="text"
        type="button"
        class="clear"
        [disabled]="!online() || busy()"
        (click)="clearAll()"
      >
        {{ 'coach.clear.action' | translate }}
      </button>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .new,
    .clear {
      justify-self: start;
    }

    .entries {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .entry {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
      padding-inline-end: var(--gp-space-1);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
    }

    .entry.current {
      border-color: var(--gp-color-action);
      box-shadow: var(--gp-glow-action-soft);
    }

    .open {
      display: grid;
      flex: 1;
      gap: var(--gp-space-1);
      min-width: 0;
      min-height: 56px;
      padding: var(--gp-space-3);
      border: 0;
      border-radius: var(--gp-radius-l);
      background: none;
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .open:hover {
      background: var(--gp-color-action-tint);
    }

    .name {
      overflow: hidden;
      font: var(--gp-text-label);
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CoachHistorySheet {
  protected readonly coach = inject(CoachService);
  protected readonly format = inject(FormatService);
  protected readonly online = inject(ConnectivityService).online;
  private readonly ref = inject<SheetRef<boolean>>(SheetRef);
  private readonly confirms = inject(ConfirmService);
  private readonly translate = inject(TranslateService);

  protected readonly history = this.coach.history;
  protected readonly busy = signal(false);

  protected titleOf(entry: CoachConversation): string {
    return entry.title ?? this.translate.instant('coach.historySheet.untitled');
  }

  protected open(entry: CoachConversation): void {
    this.coach.openConversation(entry.id);
    this.ref.close(true);
  }

  protected startNew(): void {
    this.coach.newConversation();
    this.ref.close(true);
  }

  protected async remove(entry: CoachConversation): Promise<void> {
    const confirmed = await this.confirms.confirm({
      title: this.translate.instant('coach.historySheet.deleteTitle'),
      message: this.translate.instant('coach.historySheet.deleteMessage', {
        title: this.titleOf(entry),
      }),
      confirmLabel: this.translate.instant('coach.historySheet.deleteConfirm'),
      danger: true,
    });
    if (!confirmed) return;
    this.busy.set(true);
    try {
      await this.coach.deleteConversation(entry.id);
    } finally {
      this.busy.set(false);
    }
  }

  protected async clearAll(): Promise<void> {
    const confirmed = await this.confirms.confirm({
      title: this.translate.instant('coach.clear.title'),
      message: this.translate.instant('coach.clear.message'),
      confirmLabel: this.translate.instant('coach.clear.confirm'),
      danger: true,
    });
    if (!confirmed) return;
    this.busy.set(true);
    try {
      if (await this.coach.clear()) this.ref.close(true);
    } finally {
      this.busy.set(false);
    }
  }
}

import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { LocaleService } from '../../core/i18n/locale.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import {
  CARD_AVATARS,
  CARD_QUIET_DAYS,
  type RivalHistoryEntry,
  rivalState,
} from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import { RivalService } from '../../core/rivals/rival.service';
import { Card } from '../../shared/ui/card/card';
import { RivalAvatar } from './rival-avatar';

/**
 * Kontrahenten-Karte im Dashboard (#120, docs/04 §5.3, Artboard `Main`): nur bei eingeschaltetem Modus; ohne Kontrahenten nur
 * „Kontrahent hinzufügen“. Oben die jüngste fremde Mitteilung mit „Reagieren“ (öffnet die Übersicht mit dem Reaktionsblatt),
 * darunter die Kreise der Kontrahenten nach Aktivität. Ohne Mitteilung in den letzten sieben Tagen tritt die Karte
 * zurück und zeigt nur die Kreise. Texte der Mitteilung fertig vom Server (Lese-Cache offline).
 */
@Component({
  selector: 'gp-rival-card',
  imports: [Card, RivalAvatar, RouterLink, TranslatePipe],
  template: `
    @if (empty()) {
      <gp-card class="card quiet" data-testid="home-rival-card">
        <a class="people" routerLink="/rivals/connect" data-testid="home-rival-connect">
          <span class="label">{{ 'home.rivals.title' | translate }}</span>
          <span class="add">{{ 'home.rivals.connect' | translate }}</span>
        </a>
      </gp-card>
    } @else if (visible()) {
      <gp-card class="card" [class.quiet]="!latest()" data-testid="home-rival-card">
        @if (latest(); as entry) {
          <div class="latest">
            <p class="text">
              <strong>{{ entry.sender }}</strong> {{ entry.text }}
              <span class="time">· {{ format.relative(entry.occurredAt) }}</span>
            </p>
            @if (canReact(entry)) {
              <a
                class="react"
                routerLink="/rivals"
                [queryParams]="{ event: entry.id }"
                [attr.aria-label]="'home.rivals.reactTo' | translate: { name: entry.sender }"
                data-testid="home-rival-react"
                >{{ 'home.rivals.react' | translate }}</a
              >
            }
          </div>
        }
        <a class="people" routerLink="/rivals" data-testid="home-rival-open">
          <span class="label">{{ 'home.rivals.title' | translate }}</span>
          <span class="avatars" aria-hidden="true">
            @for (contact of avatars(); track contact.id) {
              <gp-rival-avatar
                size="small"
                [name]="contact.name ?? '?'"
                [state]="state(contact)"
                [muted]="contact.muted"
              />
            }
            @if (more() > 0) {
              <span class="more">+{{ more() }}</span>
            }
          </span>
          <span class="gp-sr-only">{{
            'home.rivals.count' | translate: { count: contacts()?.rivals?.length ?? 0 }
          }}</span>
          @if (unread() > 0) {
            <span class="unread">{{
              'nav.rivalsUnreadCount' | translate: { count: unread() }
            }}</span>
          }
        </a>
      </gp-card>
    }
  `,
  styles: `
    .card {
      display: grid;
      gap: var(--gp-space-3);
    }
    .latest {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
    }
    .text {
      flex: 1;
      min-width: 0;
      margin: 0;
    }
    .time {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
    .react {
      flex: none;
      display: inline-flex;
      align-items: center;
      min-height: 48px;
      padding-inline: var(--gp-space-3);
      border-radius: var(--gp-radius-full);
      border: 1px solid var(--gp-color-action);
      color: var(--gp-color-action-text);
      font-weight: 600;
      text-decoration: none;
    }
    .people {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: 48px;
      color: var(--gp-color-text);
      text-decoration: none;
    }
    .label {
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--gp-color-text-secondary);
    }
    .avatars {
      display: flex;
      gap: var(--gp-space-1);
      align-items: center;
    }
    .more,
    .unread {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .add {
      margin-inline-start: auto;
      color: var(--gp-color-action-text);
      font-weight: 600;
    }
    .unread {
      margin-inline-start: auto;
      color: var(--gp-color-action-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalCard {
  protected readonly format = inject(FormatService);
  private readonly locale = inject(LocaleService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly overview = inject(RivalOverviewService);
  private readonly reactions = inject(RivalReactionService);
  private readonly rivals = inject(RivalService);

  protected readonly contacts = this.overview.contacts;
  protected readonly unread = this.overview.unread;
  private readonly entries = signal<readonly RivalHistoryEntry[]>([]);

  protected readonly visible = computed(
    () => this.rivals.active() && (this.contacts()?.rivals.length ?? 0) > 0,
  );
  /** Eingeschaltet, aber noch ohne Kontrahenten: nur „Kontrahent hinzufügen“ (docs/04 §5.3). */
  protected readonly empty = computed(
    () => this.rivals.active() && this.contacts()?.rivals.length === 0,
  );
  protected readonly avatars = computed(() =>
    (this.contacts()?.rivals ?? []).slice(0, CARD_AVATARS),
  );
  protected readonly more = computed(
    () => (this.contacts()?.rivals.length ?? 0) - this.avatars().length,
  );
  /** Jüngste fremde Mitteilung der letzten sieben Tage. */
  protected readonly latest = computed(() => {
    const since = Date.now() - CARD_QUIET_DAYS * 24 * 60 * 60_000;
    return (
      this.entries().find((entry) => !entry.own && new Date(entry.occurredAt).getTime() >= since) ??
      null
    );
  });

  constructor() {
    effect(() => {
      const active = this.rivals.active();
      const language = this.locale.language();
      this.connectivity.online();
      // Neue Mitteilungen kommen über den Zähler an; dann den Verlauf nachladen
      this.unread();
      if (active) untracked(() => void this.load(language));
    });
  }

  protected state(contact: Parameters<typeof rivalState>[0]) {
    return rivalState(contact, new Date());
  }

  protected canReact(entry: RivalHistoryEntry): boolean {
    const chosen = this.reactions.chosen();
    if (chosen.has(entry.id)) return !chosen.get(entry.id);
    return !entry.reactions.some((line) => line.own);
  }

  private async load(language: string): Promise<void> {
    const cached = await this.overview.cachedHistory(language, null);
    if (cached && this.entries().length === 0) this.entries.set(cached.entries);
    try {
      const page = await this.overview.history(language, null);
      this.entries.set(page.value.entries);
    } catch {
      // Offline ohne Cache: nur die Kreise
    }
  }
}

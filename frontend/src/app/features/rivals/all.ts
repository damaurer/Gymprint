import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { type RivalContact, matchesSearch, rivalState } from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { Icon } from '../../shared/icon/icon';
import { Field, Input } from '../../shared/ui/form/field';
import { RivalAvatar } from './rival-avatar';

/**
 * Alle Kontrahenten unter `/rivals/all` (#120, Artboard `KontrahentenAlle`, ab zehn Kontrahenten über „Alle“ in der
 * Reihe und aus den Einstellungen): durchsuchbar, nach letzter Aktivität, je Zeile Zustand als Text. Offline aus dem
 * Lese-Cache.
 */
@Component({
  selector: 'gp-rival-all',
  imports: [Field, Icon, Input, RivalAvatar, RouterLink, TranslatePipe],
  template: `
    <h2 class="gp-sr-only">{{ 'rivals.all.title' | translate }}</h2>
    <gp-field [label]="'rivals.all.search' | translate">
      <input
        gpInput
        type="search"
        autocomplete="off"
        [value]="query()"
        (input)="query.set($any($event.target).value)"
        data-testid="rival-all-search"
      />
    </gp-field>
    @if (contacts(); as list) {
      <p class="count" role="status">
        {{
          (query().trim() ? 'rivals.all.found' : 'rivals.all.count')
            | translate: { shown: shown().length, count: list.rivals.length, max: list.max }
        }}
      </p>
      <ul class="list" role="list">
        @for (contact of shown(); track contact.id) {
          <li>
            <a class="row" [routerLink]="['/rivals', contact.id]" data-testid="rival-all-row">
              <gp-rival-avatar
                [name]="contact.name ?? '?'"
                [state]="stateOf(contact)"
                [muted]="contact.muted"
              />
              <span class="text">
                <span class="name">{{ contact.name }}</span>
                <span class="state">{{ stateText(contact) }}</span>
              </span>
              <gp-icon name="chevron-right" />
            </a>
          </li>
        }
      </ul>
    } @else {
      <p class="count" role="status">
        {{
          (connectivity.online() ? 'rivals.overview.loading' : 'rivals.overview.offline')
            | translate
        }}
      </p>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      padding: var(--gp-space-4);
      max-width: 720px;
    }
    .count {
      margin: 0;
      font: var(--gp-text-label);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--gp-color-text-secondary);
    }
    .list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
    }
    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: 64px;
      padding: var(--gp-space-2) 0;
      border-bottom: 1px solid var(--gp-color-outline);
      color: var(--gp-color-text);
      text-decoration: none;
    }
    .text {
      display: grid;
      flex: 1;
      min-width: 0;
    }
    .name {
      font-weight: 600;
    }
    .state {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalAll {
  private readonly overview = inject(RivalOverviewService);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  protected readonly connectivity = inject(ConnectivityService);

  protected readonly query = signal('');
  protected readonly contacts = this.overview.contacts;
  protected readonly shown = computed(() =>
    (this.contacts()?.rivals ?? []).filter((contact) => matchesSearch(contact, this.query())),
  );

  constructor() {
    void this.overview.loadContacts().catch(() => undefined);
  }

  protected stateOf(contact: RivalContact) {
    return rivalState(contact, new Date());
  }

  /** „vor 12 Min. gestartet“, „heute trainiert“, „pausiert“, „stumm · zuletzt …“. */
  protected stateText(contact: RivalContact): string {
    const state = this.stateOf(contact);
    let text: string;
    if (state === 'started' && contact.lastStartedAt) {
      text = this.translate.instant('rivals.detail.started', {
        time: this.format.relative(contact.lastStartedAt),
      });
    } else if (state === 'today' || state === 'paused') {
      text = this.translate.instant(`rivals.state.${state}`);
    } else {
      text = this.translate.instant('rivals.all.last', {
        time: this.format.relative(contact.lastActivityAt),
      });
    }
    return contact.muted ? `${this.translate.instant('rivals.state.muted')} · ${text}` : text;
  }
}

import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink, RouterLinkActive } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { map } from 'rxjs';

import { Icon } from '../../shared/icon/icon';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { ListDetail } from '../list-detail';
import { PageData } from '../page';

/**
 * Platzhalter für Bereiche, die noch nicht umgesetzt sind (#36). Jeder Bereich wird trotzdem erst
 * beim Aufruf geladen; die Fachaufgaben ersetzen den Platzhalter in ihrer Routendatei.
 */
@Component({
  selector: 'gp-area-placeholder',
  imports: [EmptyState, TranslatePipe],
  template: `
    <gp-empty-state
      [icon]="data().icon ?? 'sparkle'"
      [title]="data().title ?? 'app.name' | translate"
      [text]="'shell.placeholder.text' | translate"
    />
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AreaPlaceholder {
  protected readonly data = toSignal(
    inject(ActivatedRoute).data.pipe(map((data) => data as PageData)),
    { requireSync: true },
  );
}

/** Platzhalter einer Liste mit Detailbereich (Historie, Gyms, Kontrahenten). */
@Component({
  selector: 'gp-area-list-placeholder',
  imports: [EmptyState, Icon, ListDetail, RouterLink, RouterLinkActive, TranslatePipe],
  template: `
    <gp-list-detail
      [listLabel]="'shell.list' | translate"
      [detailLabel]="'shell.detail' | translate"
    >
      <ul class="items" role="list">
        <li>
          <a class="item" routerLink="example" routerLinkActive="active">
            {{ 'shell.placeholder.example' | translate }}
            <gp-icon name="chevron-right" />
          </a>
        </li>
      </ul>
      <gp-empty-state
        gpDetailEmpty
        [icon]="data().icon ?? 'sparkle'"
        [title]="data().title ?? 'app.name' | translate"
        [text]="'shell.placeholder.text' | translate"
      />
    </gp-list-detail>
  `,
  styles: `
    .items {
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      min-height: var(--gp-touch-min);
      padding: 0 var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      color: var(--gp-color-text);
      text-decoration: none;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AreaListPlaceholder {
  protected readonly data = toSignal(
    inject(ActivatedRoute).data.pipe(map((data) => data as PageData)),
    { requireSync: true },
  );
}

import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { Provenance } from '../../core/profile/profile';

/** Herkunft eines Abschnitts (#105): „Aus dem Gespräch am 12.11.“ und, falls vorhanden, das Zitat; „Aus dem Formular am …“ (#112). */
@Component({
  selector: 'gp-provenance-line',
  imports: [TranslatePipe],
  template: `
    @if (provenance(); as provenance) {
      @if (provenance.origin === 'conversation') {
        <p class="line" data-testid="profile-provenance">
          <span class="when">{{
            'profile.page.fromConversationOn'
              | translate: { date: format.date(provenance.recordedAt, 'short') }
          }}</span>
          @if (provenance.quote) {
            <q class="quote">{{ provenance.quote }}</q>
          }
        </p>
      } @else if (provenance.origin === 'form') {
        <p class="line" data-testid="profile-provenance">
          <span class="when">{{
            'profile.page.fromFormOn'
              | translate: { date: format.date(provenance.recordedAt, 'short') }
          }}</span>
        </p>
      }
    }
  `,
  styles: `
    .line {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .quote {
      font-style: italic;
      color: var(--gp-color-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProvenanceLine {
  readonly provenance = input.required<Provenance | null>();
  protected readonly format = inject(FormatService);
}

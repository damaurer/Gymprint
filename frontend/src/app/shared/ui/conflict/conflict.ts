import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { ChangeDetectionStrategy, Component, Injectable, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../button/button';
import { SheetService } from '../sheet/sheet.service';

/** Ein Feld mit beiden Fassungen, schon für die Anzeige aufbereitet (übersetzt, formatiert). */
export interface ConflictField {
  readonly label: string;
  readonly local: string;
  readonly server: string;
}

export interface ConflictOptions {
  readonly title: string;
  /** Erklärung, z. B. „Auf einem anderen Gerät wurde dieser Plan auch geändert.“ */
  readonly message?: string;
  readonly fields: readonly ConflictField[];
  /** Übersetzte Beschriftung der Schaltflächen; ohne Angabe „Diese Fassung behalten“ bzw. „… übernehmen“. */
  readonly keep?: { readonly local: string; readonly server: string };
}

export type ConflictVersion = 'local' | 'server';

/**
 * Zwei Fassungen nebeneinander, eine wählen (#50, FA-PWA-05). Allgemeiner Baustein; Pläne nutzen ihn in #59.
 * Auf dem Smartphone untereinander, ab 600 px nebeneinander.
 */
@Component({
  selector: 'gp-conflict',
  imports: [Button, TranslatePipe],
  template: `
    <h2 class="title">{{ data.title }}</h2>
    @if (data.message) {
      <p class="message">{{ data.message }}</p>
    }
    <div class="versions">
      @for (version of versions; track version) {
        <section class="version" [attr.aria-labelledby]="'gp-conflict-' + version">
          <h3 class="heading" [id]="'gp-conflict-' + version">
            {{ 'ui.conflict.' + version | translate }}
          </h3>
          <dl class="fields">
            @for (field of data.fields; track field.label) {
              <div class="field" [class.differs]="field.local !== field.server">
                <dt>{{ field.label }}</dt>
                <dd>{{ version === 'local' ? field.local : field.server }}</dd>
              </div>
            }
          </dl>
          <button
            [gpButton]="version === 'local' ? 'primary' : 'secondary'"
            type="button"
            (click)="ref.close(version)"
          >
            {{ data.keep ? data.keep[version] : ('ui.conflict.keep.' + version | translate) }}
          </button>
        </section>
      }
    </div>
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .message {
      color: var(--gp-color-text-secondary);
    }

    .versions {
      display: grid;
      gap: var(--gp-space-4);
    }

    @include bp.from(bp.$medium) {
      .versions {
        grid-template-columns: 1fr 1fr;
      }
    }

    .version {
      display: grid;
      align-content: start;
      gap: var(--gp-space-3);
      padding: var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    .heading {
      font: var(--gp-text-title-m);
    }

    .fields {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
    }

    .field dt {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .field dd {
      margin: 0;
      overflow-wrap: anywhere;
      /* Mehrzeilige Werte, z. B. die Übungen eines Plans */
      white-space: pre-line;
    }

    .differs dd {
      font-weight: 700;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Conflict {
  protected readonly data = inject<ConflictOptions>(DIALOG_DATA);
  protected readonly ref = inject<DialogRef<ConflictVersion>>(DialogRef);
  protected readonly versions: readonly ConflictVersion[] = ['local', 'server'];
}

/** Öffnet das Konflikt-Sheet; `undefined`, wenn die Person ohne Wahl schließt. */
@Injectable({ providedIn: 'root' })
export class ConflictService {
  private readonly sheets = inject(SheetService);

  choose(options: ConflictOptions): Promise<ConflictVersion | undefined> {
    return this.sheets.open<ConflictVersion, ConflictOptions>(Conflict, {
      label: options.title,
      data: options,
    }).result;
  }
}

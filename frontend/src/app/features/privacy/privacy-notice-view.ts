import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  numberAttribute,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { DatePipe } from '../../core/format/format.pipes';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { PrivacyNotice } from '../../core/privacy/privacy';
import { MarkdownView } from '../../shared/markdown/markdown-view';

/** Volltext der Datenschutzhinweise in der Sprache der App mit Version und Stand (#45, FA-SET-11). */
@Component({
  selector: 'gp-privacy-notice',
  imports: [DatePipe, MarkdownView, TranslatePipe],
  template: `
    <p class="meta">
      {{
        'privacy.notice.version'
          | translate
            : { version: notice().noticeVersion, date: notice().validFrom | gpDate: 'year' }
      }}
    </p>
    <gp-markdown [source]="text()" [headingLevel]="headingLevel()" />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PrivacyNoticeView {
  private readonly preferences = inject(PreferencesService);

  readonly notice = input.required<PrivacyNotice>();
  /** Ebene für `#` im Text, passend zur umgebenden Seite. */
  readonly headingLevel = input(2, { transform: numberAttribute });

  protected readonly text = computed(() =>
    this.preferences.language() === 'en' ? this.notice().textEn : this.notice().textDe,
  );
}

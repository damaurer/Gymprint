import {
  ChangeDetectionStrategy,
  Component,
  computed,
  forwardRef,
  inject,
  input,
  model,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NG_VALUE_ACCESSOR } from '@angular/forms';
import { TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { ModelValueAccessor } from './value-accessor';

/** ISO-Wochentage 1 (Montag) bis 7 (Sonntag). */
export type IsoWeekday = 1 | 2 | 3 | 4 | 5 | 6 | 7;
const WEEKDAYS: readonly IsoWeekday[] = [1, 2, 3, 4, 5, 6, 7];

/**
 * Wochentagsauswahl (Trainingstage, Erinnerungen): sieben Umschalter mit aria-pressed. Kurznamen
 * kommen aus Intl in der gewählten Sprache, der zugängliche Name ist der volle Tagesname.
 */
@Component({
  selector: 'gp-weekdays',
  template: `
    <div class="days" role="group" [attr.aria-label]="label()">
      @for (day of days(); track day.iso) {
        <button
          type="button"
          class="day"
          [attr.aria-pressed]="value().includes(day.iso)"
          [attr.aria-label]="day.long"
          [disabled]="formDisabled()"
          (click)="toggle(day.iso)"
          (blur)="onTouched()"
        >
          {{ day.short }}
        </button>
      }
    </div>
  `,
  styleUrl: './weekdays.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [{ provide: NG_VALUE_ACCESSOR, useExisting: forwardRef(() => Weekdays), multi: true }],
})
export class Weekdays extends ModelValueAccessor<readonly IsoWeekday[]> {
  readonly label = input.required<string>();
  readonly value = model<readonly IsoWeekday[]>([]);

  private readonly translate = inject(TranslateService);
  private readonly language = toSignal(
    this.translate.onLangChange.pipe(map((event) => event.lang)),
    {
      initialValue: this.translate.getCurrentLang() ?? 'de',
    },
  );

  protected readonly days = computed(() => {
    const short = new Intl.DateTimeFormat(this.language(), { weekday: 'short', timeZone: 'UTC' });
    const long = new Intl.DateTimeFormat(this.language(), { weekday: 'long', timeZone: 'UTC' });
    // 5. Januar 2026 ist ein Montag
    return WEEKDAYS.map((iso) => {
      const date = new Date(Date.UTC(2026, 0, 4 + iso));
      return { iso, short: short.format(date).replace('.', ''), long: long.format(date) };
    });
  });

  protected toggle(day: IsoWeekday): void {
    const selected = this.value();
    this.update(
      selected.includes(day)
        ? selected.filter((value) => value !== day)
        : [...selected, day].sort((a, b) => a - b),
    );
  }

  protected emptyValue(): readonly IsoWeekday[] {
    return [];
  }
}

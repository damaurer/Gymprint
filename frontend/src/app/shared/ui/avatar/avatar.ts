import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslateService } from '@ngx-translate/core';

export type AvatarStatus = 'none' | 'active' | 'muted';

/** Anzahl der Tönungen, aus Tokens abgeleitet (avatar.scss). */
const TONES = 6;

/** Initialen aus den ersten beiden Wörtern, sonst die ersten beiden Zeichen. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const letters = words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? '').slice(0, 2);
  return letters.toLocaleUpperCase();
}

/** Stabile Tönung je Name (gleicher Name, gleiche Farbe auf allen Geräten). */
export function tone(name: string): number {
  let hash = 0;
  for (const character of name) hash = (hash * 31 + character.codePointAt(0)!) >>> 0;
  return hash % TONES;
}

/**
 * Avatar (docs/04 §6): Kreis mit Initialen und aus dem Namen abgeleiteter Tönung. Zustände zeigt
 * er als Ring und Punkt und nennt sie im Namen für Screenreader; daneben steht in Listen der Text.
 */
@Component({
  selector: 'gp-avatar',
  template: `<span class="initials" aria-hidden="true">{{ letters() }}</span>
    @if (status() !== 'none') {
      <span class="dot" aria-hidden="true"></span>
    }`,
  styleUrl: './avatar.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    role: 'img',
    '[attr.aria-label]': 'accessibleName()',
    '[class]': "'tone-' + toneIndex() + ' status-' + status()",
  },
})
export class Avatar {
  readonly name = input.required<string>();
  readonly status = input<AvatarStatus>('none');

  private readonly translate = inject(TranslateService);
  private readonly language = toSignal(this.translate.onLangChange);

  protected readonly letters = computed(() => initials(this.name()));
  protected readonly toneIndex = computed(() => tone(this.name()));
  protected readonly accessibleName = computed(() => {
    this.language();
    const status = this.status();
    return status === 'none'
      ? this.name()
      : `${this.name()}, ${this.translate.instant(`ui.avatar.status.${status}`)}`;
  });
}

import { Injectable, inject } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { RouterStateSnapshot, TitleStrategy } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';

import { pageOf } from './page';

/**
 * Fenstertitel aus dem Seitentitel der Route, übersetzt: „Pläne · Gymprint“. Screenreader sagen ihn
 * beim Seitenwechsel an; bei Sprachwechsel wird er neu gesetzt.
 */
@Injectable({ providedIn: 'root' })
export class TranslatedTitleStrategy extends TitleStrategy {
  private readonly title = inject(Title);
  private readonly translate = inject(TranslateService);
  private last?: RouterStateSnapshot;

  constructor() {
    super();
    this.translate.onLangChange.subscribe(() => this.last && this.updateTitle(this.last));
  }

  override updateTitle(snapshot: RouterStateSnapshot): void {
    this.last = snapshot;
    const page = pageOf(snapshot.root);
    this.translate.get(['app.name', page.title]).subscribe((texts: Record<string, string>) => {
      const app = texts['app.name'];
      const title = texts[page.title];
      this.title.setTitle(page.title === 'app.name' || page.brand ? app : `${title} · ${app}`);
    });
  }
}

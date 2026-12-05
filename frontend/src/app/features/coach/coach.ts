import { ChangeDetectionStrategy, Component } from '@angular/core';

import { CoachChat } from './coach-chat';

/** Seite `/coach` (#101, docs/04 §5.11): der Chat über die volle Breite des Inhaltsbereichs. */
@Component({
  selector: 'gp-coach',
  imports: [CoachChat],
  template: `<gp-coach-chat variant="page" />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Coach {}

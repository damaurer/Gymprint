import { ChangeDetectionStrategy, Component, OnInit, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';

/** Platzhalter des Dashboards im Rahmen (#76). */
@Component({
  selector: 'gp-home',
  imports: [TranslatePipe],
  templateUrl: './home.html',
  styleUrl: './home.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Home implements OnInit {
  protected readonly accountService = inject(AccountService);

  ngOnInit(): void {
    this.accountService.ensureLoaded().catch(() => undefined);
  }
}

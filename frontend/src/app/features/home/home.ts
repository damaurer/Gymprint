import { ChangeDetectionStrategy, Component, OnInit, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { Button } from '../../shared/ui/button/button';

/** Platzhalter des Dashboards im Rahmen (#76); bis dahin mit dem Weg zur Historie (#75). */
@Component({
  selector: 'gp-home',
  imports: [Button, RouterLink, TranslatePipe],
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

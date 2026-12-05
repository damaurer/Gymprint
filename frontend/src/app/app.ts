import { ChangeDetectionStrategy, Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

import { registerHelpShortcut } from './core/shortcuts/help-shortcut';
import { ToastRegion } from './shared/ui/toast/toast-region';

@Component({
  selector: 'gp-root',
  imports: [RouterOutlet, ToastRegion],
  template: '<router-outlet /><gp-toast-region />',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class App {
  constructor() {
    // '?' gilt überall, auch im Training ohne Rahmen (Klärung #23 Punkt 8).
    registerHelpShortcut();
  }
}

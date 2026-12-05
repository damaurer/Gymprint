import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';
import { Settings } from './settings';

export const routes: Routes = [
  {
    path: '',
    canMatch: [withAreaTranslations('settings')],
    component: Settings,
    data: { title: 'nav.settings' } satisfies PageData,
  },
];

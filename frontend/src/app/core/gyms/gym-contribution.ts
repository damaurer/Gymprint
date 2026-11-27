import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

/** Eigene Mitwirkung an Gym-Daten (#90, FA-GYM-20): bestätigte und gepflegte Geräte, nur für die Person selbst. */
export interface GymContribution {
  readonly confirmed: number;
  readonly maintained: number;
}

/** `GET /api/account/gym-contribution`; nur online, nicht im Spiegel. */
@Injectable({ providedIn: 'root' })
export class GymContributionApi {
  private readonly http = inject(HttpClient);

  load(): Promise<GymContribution> {
    return firstValueFrom(this.http.get<GymContribution>('/api/account/gym-contribution'));
  }
}

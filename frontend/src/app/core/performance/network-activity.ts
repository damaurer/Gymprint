import { HttpInterceptorFn } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { finalize } from 'rxjs';

/**
 * Laufende Anfragen über `HttpClient` (#278): `FirstRenderService` wartet nach der ersten Navigation, bis keine mehr
 * offen ist, damit Hintergrundabzüge nicht mit den Daten der ersten Seite um die Leitung konkurrieren.
 */
@Injectable({ providedIn: 'root' })
export class NetworkActivity {
  private readonly pendingState = signal(0);
  readonly pending = this.pendingState.asReadonly();

  started(): void {
    this.pendingState.update((count) => count + 1);
  }

  finished(): void {
    this.pendingState.update((count) => Math.max(0, count - 1));
  }
}

export const networkActivityInterceptor: HttpInterceptorFn = (request, next) => {
  const activity = inject(NetworkActivity);
  activity.started();
  return next(request).pipe(finalize(() => activity.finished()));
};

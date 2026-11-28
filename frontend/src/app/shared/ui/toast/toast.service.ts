import { Injectable, signal } from '@angular/core';

export interface ToastOptions {
  /** Beschriftung der einen Aktion, z. B. „Rückgängig“ (bereits übersetzt). */
  readonly actionLabel?: string;
  readonly action?: () => void;
  /** Anzeigedauer in ms; ohne Aktion 5 s, mit Aktion 10 s. */
  readonly duration?: number;
  /**
   * `top`: am oberen Rand, z. B. für eingehende Reaktionen während des Trainings (docs/04 §5.7), damit die Erfassung
   * unten frei bleibt. Standard unten.
   */
  readonly placement?: 'bottom' | 'top';
}

export interface Toast extends ToastOptions {
  readonly id: number;
  readonly message: string;
  readonly duration: number;
}

/** Höchstens so viele Toasts gleichzeitig; ältere weichen. */
const MAX_VISIBLE = 3;

/**
 * Kurze Rückmeldungen (docs/04 §4.1, §6). Texte kommen übersetzt herein. Die Anzeige übernimmt
 * `gp-toast-region` im App-Rahmen; das Ausblenden pausiert, solange Zeiger oder Fokus darauf liegen.
 */
@Injectable({ providedIn: 'root' })
export class ToastService {
  private nextId = 0;
  private readonly items = signal<readonly Toast[]>([]);
  readonly toasts = this.items.asReadonly();

  show(message: string, options: ToastOptions = {}): number {
    const toast: Toast = {
      ...options,
      id: this.nextId++,
      message,
      duration: options.duration ?? (options.action ? 10_000 : 5_000),
    };
    this.items.update((items) => [...items, toast].slice(-MAX_VISIBLE));
    return toast.id;
  }

  dismiss(id: number): void {
    this.items.update((items) => items.filter((item) => item.id !== id));
  }
}

import { Injectable, TemplateRef, inject, signal } from '@angular/core';

import { ConnectivityService } from '../core/offline/connectivity.service';
import { LocalStore } from '../core/offline/local-store.service';
import { SyncService } from '../core/offline/sync.service';
import { PwaUpdateService } from '../core/pwa/pwa-update.service';
import { DeviceSettingsService } from '../core/settings/device-settings.service';

/** Zustand der KI-Schaltfläche (docs/04 §4.1, §8). */
export type AiState = 'ready' | 'working' | 'action' | 'error';

/**
 * Zustand des App-Rahmens, den Fachbereiche setzen. KI-Zustand setzt der KI-Store (`CoachService`, #101); Platzhalter
 * füllen noch: Kontrahenten (#115 ff.). Verbindung, Warteschlange und Konflikte kommen aus der
 * Synchronisation (#50).
 */
@Injectable({ providedIn: 'root' })
export class ShellStateService {
  readonly aiState = signal<AiState>('ready');
  /** Kurzer Text zum Zustand, z. B. „Planvorschlag“; erscheint in der Seitenleiste. */
  readonly aiDetail = signal<string | null>(null);
  /** Seitenpanel des KI-Trainers auf dem Desktop; je Gerät gemerkt. */
  readonly aiPanelOpen = inject(DeviceSettingsService).coachPanel;
  /** Langes Drücken der KI-Schaltfläche (#114): der nächste Chat startet sofort die Spracheingabe. */
  readonly dictationRequested = signal(false);

  readonly rivalsEnabled = signal(false);
  readonly rivalsUnread = signal(0);

  readonly offline = inject(ConnectivityService).offline;
  readonly pendingChanges = inject(LocalStore).pendingChanges;
  readonly conflicts = inject(SyncService).conflictCount;
  /** Neue Version wartet auf Bestätigung (Service Worker, #38). */
  readonly updateAvailable = inject(PwaUpdateService).available;

  /** Höchstens eine kontextbezogene Aktion rechts in der Kopfzeile (gpHeaderAction). */
  readonly headerAction = signal<TemplateRef<unknown> | null>(null);
}

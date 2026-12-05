package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Wofür eine Modellkonfiguration gilt (#96, E-31): {@link #CHAT} für Trainer, Pläne und Chat, {@link #VOICE} für das
 * schnelle Modell der Sprachbefehle, {@link #EQUIPMENT_PHOTO} für die Geräteerkennung per Foto (#253, ADR 0109; Modell
 * mit Bildeingabe). Je Zweck ist höchstens eine Konfiguration aktiv.
 */
public enum AiPurpose implements WireValue {
    CHAT,
    VOICE,
    EQUIPMENT_PHOTO,
}

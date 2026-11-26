package app.gymprint.plan.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Herkunft eines Plans (FA-PLAN-11): eigen, vom KI-Trainer als einzelner Plan oder im Programm, als Kopie eines
 * geteilten Plans oder aus einer Datei. Nur {@link #OWN} und {@link #IMPORTED} darf das Gerät selbst setzen.
 */
public enum PlanOrigin implements WireValue {
    OWN,
    AI_PLAN,
    AI_PROGRAM,
    SHARED,
    IMPORTED,
}

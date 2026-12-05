package app.gymprint.plan.domain;

import app.gymprint.exercise.domain.WireValue;

/** Einheit der Intensität einer Satzvorlage (docs/02 §3.3), z. B. Stufe am Gerät, Watt oder km/h. */
public enum IntensityUnit implements WireValue {
    LEVEL, WATT, KMH,
}

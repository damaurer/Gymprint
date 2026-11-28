package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/** Status einer Vorschau des Trainers (#102, FA-EXER-12): offen bis „Übernehmen“, „Verwerfen“ oder Ablauf nach 7 Tagen. */
public enum ExerciseProposalStatus implements WireValue {
    OPEN,
    ACCEPTED,
    DISCARDED,
    EXPIRED,
}

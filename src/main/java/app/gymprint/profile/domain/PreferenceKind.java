package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Art einer Übungsvorliebe (FA-FIT-08). */
public enum PreferenceKind implements WireValue {
    FAVORITE,
    DISLIKED,
    EXCLUDED;
}

package app.gymprint.exercise.domain;

/** Prüfstatus (FA-EXER-09): fremde Quellen und Vorschläge sind ungeprüft, bis die Administration sie prüft. */
public enum ReviewStatus implements WireValue {
    REVIEWED,
    UNREVIEWED,
    REJECTED,
    MERGED,
}

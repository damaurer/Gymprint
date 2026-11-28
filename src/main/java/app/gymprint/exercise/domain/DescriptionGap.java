package app.gymprint.exercise.domain;

/**
 * Warum einer Übung eine Beschreibung fehlt (#104, ADR 0077): Grund in der Prüfliste „Beschreibungen“. In der
 * Übungsdatei steht der deutsche Wert ({@code descriptionGap}), in Datenbank und API der technische.
 */
public enum DescriptionGap implements WireValue {
    /** Der Name ist mehrdeutig; das Modell hat mit „unsicher“ geantwortet. */
    AMBIGUOUS("unsicher"),
    /** Auch der zweite Versuch hat die automatischen Prüfungen nicht bestanden. */
    CHECKS_FAILED("pruefung");

    private final String fileValue;

    DescriptionGap(String fileValue) {
        this.fileValue = fileValue;
    }

    public String fileValue() {
        return fileValue;
    }

    public static DescriptionGap ofFile(String value) {
        for (DescriptionGap gap : values()) {
            if (gap.fileValue.equals(value)) {
                return gap;
            }
        }
        throw new IllegalArgumentException("unknown description gap: " + value);
    }
}

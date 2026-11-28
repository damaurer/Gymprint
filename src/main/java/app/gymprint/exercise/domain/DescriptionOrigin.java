package app.gymprint.exercise.domain;

/**
 * Herkunft einer Übungsbeschreibung je Sprache (#104, E-56, ADR 0077). In der Übungsdatei stehen die deutschen Werte
 * aus docs/06 ({@code quelle}, {@code uebersetzt}, {@code generiert}), in Datenbank und API die technischen.
 */
public enum DescriptionOrigin implements WireValue {
    /** Aus der Quelle übernommen (LOCALlift, free-exercise-db); nie aus wger (E-55). */
    SOURCE("quelle"),
    /** Vom Trainer aus der anderen Sprache übersetzt und auf den Stil von Gymprint gebracht. */
    TRANSLATED("uebersetzt"),
    /** Vom Trainer aus Name und normierten Angaben verfasst. */
    GENERATED("generiert"),
    /** Von der Administration geschrieben oder geändert. */
    EDITED("redaktion");

    private final String fileValue;

    DescriptionOrigin(String fileValue) {
        this.fileValue = fileValue;
    }

    /** Wert in der Übungsdatei. */
    public String fileValue() {
        return fileValue;
    }

    /** Vom Trainer erzeugt: ungeprüft, bis die Administration den Text freigibt. */
    public boolean automatic() {
        return this == TRANSLATED || this == GENERATED;
    }

    public static DescriptionOrigin ofFile(String value) {
        for (DescriptionOrigin origin : values()) {
            if (origin.fileValue.equals(value)) {
                return origin;
            }
        }
        throw new IllegalArgumentException("unknown description source: " + value);
    }
}

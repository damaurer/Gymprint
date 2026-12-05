package app.gymprint.exercise.domain;

/** Sprache einer Übungsbeschreibung (#104); Pfadwert {@code de} bzw. {@code en}. */
public enum DescriptionLanguage implements WireValue {
    DE,
    EN;

    public DescriptionLanguage other() {
        return this == DE ? EN : DE;
    }
}

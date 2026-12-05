package app.gymprint.example;

import app.gymprint.example.domain.ExampleNote;
import app.gymprint.test.TestIds;
import java.util.UUID;

/** Builder für Testdaten nach dem Muster, das jedes Fachmodul für seine Entitäten anlegt (ADR 0005). */
public final class ExampleNoteBuilder {

    private UUID id = TestIds.id();
    private UUID ownerId = TestIds.owner();
    private String text = "Kniebeugen 5 × 5";

    public static ExampleNoteBuilder aNote() {
        return new ExampleNoteBuilder();
    }

    public ExampleNoteBuilder withId(UUID id) {
        this.id = id;
        return this;
    }

    public ExampleNoteBuilder ownedBy(UUID ownerId) {
        this.ownerId = ownerId;
        return this;
    }

    public ExampleNoteBuilder withText(String text) {
        this.text = text;
        return this;
    }

    public ExampleNote build() {
        return new ExampleNote(id, ownerId, text);
    }
}

package app.gymprint.example.service;

import app.gymprint.example.domain.ExampleNote;
import java.time.Instant;
import java.util.UUID;

/** Darstellung nach außen; enthält die Version für optimistisches Sperren, aber nie den Eigentümer. */
public record ExampleNoteDto(UUID id, String text, long version, Instant createdAt, Instant updatedAt) {
    static ExampleNoteDto of(ExampleNote note) {
        return new ExampleNoteDto(note.getId(), note.getText(), note.getVersion(), note.getCreatedAt(), note.getUpdatedAt());
    }
}

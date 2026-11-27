package app.gymprint.example.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataStatistic;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.example.domain.ExampleNote;
import app.gymprint.example.repository.ExampleNoteRepository;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Vorlage für den Datenvertrag eines Moduls (#43): exportiert, importiert, zählt und löscht die Notizen einer
 * Person. Import über die UUID: vorhandene IDs werden übersprungen, gleiche ID mit anderem Inhalt ist ein Konflikt
 * und der vorhandene Stand bleibt (#94). Eine ID, die einer anderen Person gehört, wird nie übernommen.
 */
@Component
class ExampleNoteDataContributor implements UserDataContributor {

    static final String SECTION = "example";
    static final String TYPE = "note";

    private final ExampleNoteRepository notes;

    ExampleNoteDataContributor(ExampleNoteRepository notes) {
        this.notes = notes;
    }

    /** Format im Export; nie mit Eigentümer. */
    record NoteRecord(UUID id, String text) {}

    @Override
    public int getOrder() {
        // Reale Module tragen sich in UserDataOrder ein
        return 1000;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(ExampleNote.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        notes.findAllByOwnerIdOrderByCreatedAtAsc(ownerId).forEach(note -> writer.write(TYPE, new NoteRecord(note.getId(), note.getText())));
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (NoteRecord record : reader.read(TYPE, NoteRecord.class)) {
            var own = notes.findByIdAndOwnerId(record.id(), ownerId);
            if (own.isPresent()) {
                if (own.get().getText().equals(record.text())) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            created++;
            // Probelauf und Ausführung schreiben gleich; den Probelauf rollt die Registry zurück (#94).
            // Gehört die ID schon jemand anderem, bekommt die Notiz eine neue; Verweise folgen über ids()
            UUID id = notes.existsById(record.id()) ? UUID.randomUUID() : record.id();
            notes.save(new ExampleNote(id, ownerId, record.text()));
            reader.ids().map(record.id(), id);
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        notes.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return notes.countByOwnerId(ownerId);
    }

    /** Nur im Test: Notizen zählen als eigene Übungen, damit die Kennzahlen der Einstellungen prüfbar sind (#51). */
    @Override
    public Map<UserDataStatistic, Long> statistics(UUID ownerId) {
        return Map.of(UserDataStatistic.EXERCISES, notes.countByOwnerId(ownerId));
    }
}

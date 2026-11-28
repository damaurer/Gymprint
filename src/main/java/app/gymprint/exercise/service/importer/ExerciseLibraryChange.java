package app.gymprint.exercise.service.importer;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.HexFormat;
import liquibase.change.CheckSum;
import liquibase.change.custom.CustomChangeChecksum;
import liquibase.change.custom.CustomTaskChange;
import liquibase.database.Database;
import liquibase.database.jvm.JdbcConnection;
import liquibase.exception.CustomChangeException;
import liquibase.exception.ValidationErrors;
import liquibase.resource.ResourceAccessor;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Liquibase-Schritt für den Grundbestand (Changeset {@code exercise-0003-import-grundbestand}): liest die Datendatei
 * aus dem Klassenpfad und gleicht sie mit {@link ExerciseLibraryImporter} in der Transaktion des Changesets ab.
 *
 * <p>Die Prüfsumme ist der SHA-256 der Datei. Zusammen mit {@code runOnChange} läuft der Abgleich genau dann erneut,
 * wenn sich die Datei geändert hat; ein unbemerkt veralteter Bestand ist damit ausgeschlossen.
 */
public class ExerciseLibraryChange implements CustomTaskChange, CustomChangeChecksum {

    private static final Logger LOG = LoggerFactory.getLogger(ExerciseLibraryChange.class);

    /** Pfad im Klassenpfad, Parameter {@code resource} im Changeset. */
    private String resource;

    private String confirmation = "exercise library unchanged";

    public String getResource() {
        return resource;
    }

    public void setResource(String resource) {
        this.resource = resource;
    }

    @Override
    public void execute(Database database) throws CustomChangeException {
        if (!(database.getConnection() instanceof JdbcConnection jdbc)) {
            throw new CustomChangeException("exercise library import needs a JDBC connection");
        }
        try (InputStream input = new ByteArrayInputStream(read())) {
            ExerciseLibraryFile file = ExerciseLibraryFile.read(input);
            Connection connection = jdbc.getUnderlyingConnection();
            ExerciseLibraryImporter.Result result = new ExerciseLibraryImporter().importFile(connection, file);
            confirmation = "exercise library " + file.version() + ": " + result;
            // Nur Zählungen, keine Inhalte (TNFA-05)
            LOG.info(
                "Exercise library {} imported: {} created, {} updated, {} deactivated, {} unchanged, {} kept, {} descriptions, {} conflicts",
                file.version(),
                result.created(),
                result.updated(),
                result.deactivated(),
                result.unchanged(),
                result.kept(),
                result.descriptions(),
                result.conflicts()
            );
        } catch (IOException | SQLException | IllegalArgumentException e) {
            throw new CustomChangeException("exercise library import failed", e);
        }
    }

    @Override
    public CheckSum generateChecksum() {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(read());
            return CheckSum.compute(resource + ":" + HexFormat.of().formatHex(digest));
        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException("cannot compute checksum of " + resource, e);
        }
    }

    private byte[] read() throws IOException {
        try (InputStream input = ExerciseLibraryChange.class.getClassLoader().getResourceAsStream(resource)) {
            if (input == null) {
                throw new IOException("resource not found: " + resource);
            }
            return input.readAllBytes();
        }
    }

    @Override
    public String getConfirmationMessage() {
        return confirmation;
    }

    @Override
    public void setUp() {
        // nichts vorzubereiten
    }

    @Override
    public void setFileOpener(ResourceAccessor resourceAccessor) {
        // Die Datei kommt aus dem Klassenpfad der Anwendung, auch für die Prüfsumme (vor setFileOpener berechnet)
    }

    @Override
    public ValidationErrors validate(Database database) {
        ValidationErrors errors = new ValidationErrors();
        if (resource == null || resource.isBlank()) {
            errors.addError("resource is required");
        }
        return errors;
    }
}

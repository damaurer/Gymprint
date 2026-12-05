package app.gymprint.gym.service.catalog;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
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
 * Liquibase-Schritt für den Gerätekatalog (Changeset {@code gym-0013-equipment-catalog-import}, #132, ADR 0104): liest
 * Gerätetypen, Hersteller und Zuordnung aus dem Klassenpfad und gleicht sie in dieser Reihenfolge mit
 * {@link EquipmentCatalogImporter} ab. Die Prüfsumme ist der SHA-256 aller drei Dateien; mit {@code runOnChange} läuft
 * der Abgleich, sobald sich eine Datei geändert hat. Die Übungsbibliothek ist zu diesem Zeitpunkt schon abgeglichen
 * (Modul {@code exercise} steht im Changelog vor {@code gym}); eine neue Übung in der Zuordnung ändert die Datei und
 * damit die Prüfsumme.
 */
public class EquipmentCatalogChange implements CustomTaskChange, CustomChangeChecksum {

    private static final Logger LOG = LoggerFactory.getLogger(EquipmentCatalogChange.class);

    private String deviceTypes;
    private String assignments;
    private String manufacturers;
    private String confirmation = "equipment catalog unchanged";

    public String getDeviceTypes() {
        return deviceTypes;
    }

    public void setDeviceTypes(String deviceTypes) {
        this.deviceTypes = deviceTypes;
    }

    public String getAssignments() {
        return assignments;
    }

    public void setAssignments(String assignments) {
        this.assignments = assignments;
    }

    public String getManufacturers() {
        return manufacturers;
    }

    public void setManufacturers(String manufacturers) {
        this.manufacturers = manufacturers;
    }

    @Override
    public void execute(Database database) throws CustomChangeException {
        if (!(database.getConnection() instanceof JdbcConnection jdbc)) {
            throw new CustomChangeException("equipment catalog import needs a JDBC connection");
        }
        try {
            EquipmentCatalogImporter importer = new EquipmentCatalogImporter(jdbc.getUnderlyingConnection());
            Instant now = Instant.now();
            EquipmentCatalogImporter.Result types;
            EquipmentCatalogImporter.Result makers;
            EquipmentCatalogImporter.Result mapping;
            try (InputStream input = new ByteArrayInputStream(read(deviceTypes))) {
                types = importer.importDeviceTypes(EquipmentCatalogFiles.readDeviceTypes(input), now).result();
            }
            try (InputStream input = new ByteArrayInputStream(read(manufacturers))) {
                makers = importer.importManufacturers(EquipmentCatalogFiles.readManufacturers(input), now).result();
            }
            try (InputStream input = new ByteArrayInputStream(read(assignments))) {
                mapping = importer.importAssignments(EquipmentCatalogFiles.readAssignments(input), now).result();
            }
            confirmation = "equipment catalog: types " + types + ", manufacturers " + makers + ", assignments " + mapping;
            // Nur Zählungen, keine Inhalte (TNFA-05)
            LOG.info("Equipment catalog imported: device types {}, manufacturers {}, assignments {}", types, makers, mapping);
        } catch (IOException | RuntimeException e) {
            throw new CustomChangeException("equipment catalog import failed", e);
        }
    }

    @Override
    public CheckSum generateChecksum() {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(read(deviceTypes));
            digest.update(read(manufacturers));
            digest.update(read(assignments));
            return CheckSum.compute(deviceTypes + "+" + manufacturers + "+" + assignments + ":" + HexFormat.of().formatHex(digest.digest()));
        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException("cannot compute checksum of the equipment catalog", e);
        }
    }

    private static byte[] read(String resource) throws IOException {
        try (InputStream input = EquipmentCatalogChange.class.getClassLoader().getResourceAsStream(resource)) {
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
        // Dateien kommen aus dem Klassenpfad der Anwendung
    }

    @Override
    public ValidationErrors validate(Database database) {
        ValidationErrors errors = new ValidationErrors();
        for (String resource : new String[] { deviceTypes, assignments, manufacturers }) {
            if (resource == null || resource.isBlank()) {
                errors.addError("deviceTypes, assignments and manufacturers are required");
            }
        }
        return errors;
    }
}

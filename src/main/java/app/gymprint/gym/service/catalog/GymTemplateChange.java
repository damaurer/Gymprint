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
 * Liquibase-Schritt für die Gym-Vorlagen (Changeset {@code gym-0016-gym-template-import}, #135, ADR 0107): liest
 * {@code gym-vorlagen.json} und gleicht Vorlagen und Typmodelle mit {@link EquipmentCatalogImporter#importTemplates} ab.
 * Die Prüfsumme umfasst auch Gerätetypen und Zuordnung, weil die Typmodelle ihnen folgen; der Schritt läuft nach
 * {@code gym-0013-equipment-catalog-import}.
 */
public class GymTemplateChange implements CustomTaskChange, CustomChangeChecksum {

    private static final Logger LOG = LoggerFactory.getLogger(GymTemplateChange.class);

    private String deviceTypes;
    private String assignments;
    private String templates;
    private String confirmation = "gym templates unchanged";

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

    public String getTemplates() {
        return templates;
    }

    public void setTemplates(String templates) {
        this.templates = templates;
    }

    @Override
    public void execute(Database database) throws CustomChangeException {
        if (!(database.getConnection() instanceof JdbcConnection jdbc)) {
            throw new CustomChangeException("gym template import needs a JDBC connection");
        }
        try (InputStream input = new ByteArrayInputStream(read(templates))) {
            EquipmentCatalogImporter importer = new EquipmentCatalogImporter(jdbc.getUnderlyingConnection());
            EquipmentCatalogImporter.Result result = importer.importTemplates(EquipmentCatalogFiles.readTemplates(input), Instant.now()).result();
            confirmation = "gym templates: " + result;
            // Nur Zählungen (TNFA-05)
            LOG.info("Gym templates imported: {}", result);
        } catch (IOException | RuntimeException e) {
            throw new CustomChangeException("gym template import failed", e);
        }
    }

    @Override
    public CheckSum generateChecksum() {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(read(deviceTypes));
            digest.update(read(assignments));
            digest.update(read(templates));
            return CheckSum.compute(deviceTypes + "+" + assignments + "+" + templates + ":" + HexFormat.of().formatHex(digest.digest()));
        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException("cannot compute checksum of the gym templates", e);
        }
    }

    private static byte[] read(String resource) throws IOException {
        try (InputStream input = GymTemplateChange.class.getClassLoader().getResourceAsStream(resource)) {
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
        for (String resource : new String[] { deviceTypes, assignments, templates }) {
            if (resource == null || resource.isBlank()) {
                errors.addError("deviceTypes, assignments and templates are required");
            }
        }
        return errors;
    }
}

package app.gymprint.exercise.service;

import app.gymprint.config.ExerciseMediaProperties;
import app.gymprint.exercise.repository.ExerciseLibraryStore;
import app.gymprint.exercise.repository.ExerciseLibraryStore.Row;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Arrays;
import java.util.List;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import tools.jackson.databind.json.JsonMapper;

/**
 * Aufträge für den Render-Dienst (ADR 0118): schreibt regelmäßig alle Übungen für alle (Grundbestand, vom Trainer oder
 * aus der Administration ergänzt) mit Slug, englischem Namen, Bewegungsmuster, Gerät und Muskelgruppen nach
 * {@code requests.json} im Ordner {@code gymprint.exercise-media.queue-location}. Der Dienst rendert daraus Clips für
 * Übungen mit passender Bewegung auf das Volume; ohne Clip zeigt die App „Animation folgt“. Eigene (private) Übungen
 * stehen nicht darin. Die Datei enthält nur Normwerte und Namen der Bibliothek, keine Personen; sie wird nur bei Änderungen ersetzt (atomar über eine temporäre Datei).
 */
@Service
public class ExerciseMediaRequests {

    static final String FILE = "requests.json";
    private static final Logger LOG = LoggerFactory.getLogger(ExerciseMediaRequests.class);

    /** Ein Auftrag: eine Übung mit den Werten, aus denen der Dienst Bewegung, Gerät und Muskeln wählt. */
    public record Request(
            String slug, String nameEn, String movementPattern, String equipment, List<String> muscleGroups) {}

    record Requests(int version, List<Request> exercises) {}

    private final ExerciseMediaProperties properties;
    private final ExerciseLibraryStore library;
    private final JsonMapper json;

    public ExerciseMediaRequests(ExerciseMediaProperties properties, ExerciseLibraryStore library, JsonMapper json) {
        this.properties = properties;
        this.library = library;
        this.json = json;
    }

    @Scheduled(cron = "${gymprint.exercise-media.cron:0 */10 * * * *}", zone = "UTC")
    @SchedulerLock(name = "exercise-media-requests", lockAtMostFor = "PT5M", lockAtLeastFor = "PT10S")
    public void write() {
        String folder = properties.queueLocation();
        if (folder == null || folder.isBlank()) {
            return;
        }
        try {
            write(Path.of(folder));
        } catch (IOException e) {
            LOG.warn("Aufträge für den Render-Dienst nicht geschrieben: {}", e.getClass().getSimpleName());
        }
    }

    /** Schreibt die Aufträge; {@code true}, wenn sich die Datei geändert hat. */
    boolean write(Path folder) throws IOException {
        Files.createDirectories(folder);
        List<Request> requests = requests();
        byte[] content = json.writeValueAsBytes(new Requests(1, requests));
        Path target = folder.resolve(FILE);
        if (Files.exists(target) && Arrays.equals(Files.readAllBytes(target), content)) {
            return false;
        }
        Path temp = Files.createTempFile(folder, ".requests", ".json");
        Files.write(temp, content);
        // Der Render-Dienst läuft unter eigener Kennung und darf nur lesen
        if (Files.getFileStore(temp).supportsFileAttributeView(PosixFileAttributeView.class)) {
            Files.setPosixFilePermissions(temp, PosixFilePermissions.fromString("rw-r--r--"));
        }
        Files.move(temp, target, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        LOG.info("Aufträge für den Render-Dienst: {} Übungen", requests.size());
        return true;
    }

    List<Request> requests() {
        return library.allPublic().stream()
                .filter(row -> row.active() && row.mergedIntoId() == null)
                .map(ExerciseMediaRequests::request)
                .toList();
    }

    private static Request request(Row row) {
        return new Request(row.slug(), row.nameEn(), row.movementPattern(), row.equipment(), row.muscleGroups());
    }
}

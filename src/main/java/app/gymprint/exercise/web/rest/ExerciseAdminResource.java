package app.gymprint.exercise.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.exercise.domain.DescriptionLanguage;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.service.ExerciseAdminService;
import app.gymprint.exercise.service.ExerciseAdminService.DescriptionReviewDto;
import app.gymprint.exercise.service.ExerciseAdminService.AdminExerciseDto;
import app.gymprint.exercise.service.ExerciseAdminService.MergeResultDto;
import app.gymprint.exercise.service.ExerciseAdminService.ReviewItemDto;
import app.gymprint.exercise.service.ExerciseImportService;
import app.gymprint.exercise.service.ExerciseImportService.ImportDto;
import app.gymprint.web.rest.errors.NotFoundException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Übungsbibliothek in der Administration (#57, FA-EXER-09, FA-ADM-01, ADR 0032): Prüfliste, Pflege und Import neuer
 * Fassungen der Übungsdatei. Nur ROLE_ADMIN ({@code /api/admin/**}). Felder wie im Sync-Protokoll eigener Übungen
 * ({@code nameDe}, {@code muscleGroups} …, normierte Werte als technische Werte); jede Änderung nennt den Stand
 * ({@code version}), ein veralteter ergibt 409.
 */
@RestController
@RequestMapping("/api/admin/exercises")
public class ExerciseAdminResource {

    private final ExerciseAdminService admin;
    private final ExerciseImportService imports;
    private final CurrentUserService currentUser;

    public ExerciseAdminResource(ExerciseAdminService admin, ExerciseImportService imports, CurrentUserService currentUser) {
        this.admin = admin;
        this.imports = imports;
        this.currentUser = currentUser;
    }

    public record VersionRequest(@NotNull Long version) {}

    public record ChangeRequest(@NotNull Long version, @NotNull Map<String, Object> fields, Boolean approve) {}

    public record CreateRequest(@NotNull Map<String, Object> fields) {}

    public record MergeRequest(@NotNull Long version, @NotNull UUID targetId) {}

    public record DescriptionRequest(@NotNull Long version, @NotNull String text) {}

    /** Offene Vorschläge, häufig verwendete zuerst. */
    @GetMapping("/review")
    public List<ReviewItemDto> review() {
        return admin.reviewList();
    }

    /** Prüfliste „Beschreibungen“ (#104): automatische, ungeprüfte und fehlende Texte, häufig verwendete zuerst. */
    @GetMapping("/descriptions")
    public DescriptionReviewDto descriptions() {
        return admin.descriptionReview();
    }

    /** Beschreibung freigeben; {@code language} ist {@code de} oder {@code en}. */
    @PostMapping("/{id}/descriptions/{language}/approve")
    public AdminExerciseDto approveDescription(@PathVariable UUID id, @PathVariable String language, @Valid @RequestBody VersionRequest request) {
        return admin.approveDescription(currentUser.ownerId(), id, language(language), request.version());
    }

    /** Beschreibung bearbeiten: neuer Text, gilt als geprüft. */
    @PutMapping("/{id}/descriptions/{language}")
    public AdminExerciseDto editDescription(@PathVariable UUID id, @PathVariable String language, @Valid @RequestBody DescriptionRequest request) {
        return admin.editDescription(currentUser.ownerId(), id, language(language), request.version(), request.text());
    }

    /** Beschreibung verwerfen: Es gilt wieder der Text der anderen Sprache bzw. keiner. */
    @PostMapping("/{id}/descriptions/{language}/discard")
    public AdminExerciseDto discardDescription(@PathVariable UUID id, @PathVariable String language, @Valid @RequestBody VersionRequest request) {
        return admin.discardDescription(currentUser.ownerId(), id, language(language), request.version());
    }

    private static DescriptionLanguage language(String value) {
        try {
            return WireValue.parse(DescriptionLanguage.class, value);
        } catch (IllegalArgumentException e) {
            throw new NotFoundException();
        }
    }

    /** Übung für alle mit Stand; private Übungen ergeben 404. */
    @GetMapping("/{id}")
    public AdminExerciseDto get(@PathVariable UUID id) {
        return admin.get(id);
    }

    /** Neue Übung für alle, sofort geprüft. */
    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public AdminExerciseDto create(@Valid @RequestBody CreateRequest request) {
        return admin.create(currentUser.ownerId(), request.fields());
    }

    /** Ändern bzw. korrigieren, mit {@code approve} danach freigeben. */
    @PutMapping("/{id}")
    public AdminExerciseDto change(@PathVariable UUID id, @Valid @RequestBody ChangeRequest request) {
        return admin.change(currentUser.ownerId(), id, request.version(), request.fields(), Boolean.TRUE.equals(request.approve()));
    }

    @PostMapping("/{id}/approve")
    public AdminExerciseDto approve(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.approve(currentUser.ownerId(), id, request.version());
    }

    @PostMapping("/{id}/reject")
    public AdminExerciseDto reject(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.reject(currentUser.ownerId(), id, request.version());
    }

    /** Mit einer vorhandenen Übung zusammenführen; alle Verweise aller Personen zeigen danach auf das Ziel. */
    @PostMapping("/{id}/merge")
    public MergeResultDto merge(@PathVariable UUID id, @Valid @RequestBody MergeRequest request) {
        return admin.merge(currentUser.ownerId(), id, request.version(), request.targetId());
    }

    @PostMapping("/{id}/deactivate")
    public AdminExerciseDto deactivate(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.changeActive(currentUser.ownerId(), id, request.version(), false);
    }

    @PostMapping("/{id}/activate")
    public AdminExerciseDto activate(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.changeActive(currentUser.ownerId(), id, request.version(), true);
    }

    /** Neue Fassung der Übungsdatei hochladen: Prüfung und Vorschau, noch ohne Änderung an der Bibliothek. */
    @PostMapping(path = "/imports", consumes = MediaType.APPLICATION_JSON_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public ImportDto preview(@RequestBody byte[] content) {
        return imports.preview(currentUser.ownerId(), content);
    }

    /** Protokoll der Imports, neueste zuerst. */
    @GetMapping("/imports")
    public List<ImportDto> importLog() {
        return imports.recent();
    }

    @PostMapping("/imports/{id}/execute")
    public ImportDto execute(@PathVariable UUID id) {
        return imports.execute(currentUser.ownerId(), id);
    }

    @PostMapping("/imports/{id}/discard")
    public ImportDto discard(@PathVariable UUID id) {
        return imports.discard(currentUser.ownerId(), id);
    }
}

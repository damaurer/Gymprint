package app.gymprint.exercise.service;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Difficulty;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.ExerciseSearchText;
import app.gymprint.exercise.domain.ExerciseVisibility;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.repository.ExerciseLibraryStore;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.zip.GZIPOutputStream;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import tools.jackson.databind.json.JsonMapper;

/**
 * Gemeinsame Übungsbibliothek (#54, ADR 0029): Suche, Detail, Bibliotheksversion, Gesamtabzug für die Spiegelung im
 * Client (#55) und Quellen für „Über Gymprint“. Sichtbar sind Übungen für alle; eigene Übungen (#56) nur in Suche und
 * Detail ihres Eigentümers, nie im Gesamtabzug, der für alle gleich ist.
 */
@Service
public class ExerciseLibraryService {

    public static final int DEFAULT_PAGE_SIZE = 30;
    public static final int MAX_PAGE_SIZE = 100;

    private final ExerciseLibraryStore store;
    private final ExerciseRepository exercises;
    private final JsonMapper json;
    private final TransactionTemplate snapshotTx;

    /** Gesamtabzug je Version; nach einer Änderung ist die alte Version nach kurzer Zeit verdrängt. */
    private final Cache<String, Snapshot> snapshots = Caffeine.newBuilder().maximumSize(2).build();

    public ExerciseLibraryService(ExerciseLibraryStore store, ExerciseRepository exercises, JsonMapper json, PlatformTransactionManager transactions) {
        this.store = store;
        this.exercises = exercises;
        this.json = json;
        this.snapshotTx = new TransactionTemplate(transactions);
        // Version und Übungen aus demselben Stand, auch wenn parallel importiert wird
        this.snapshotTx.setIsolationLevel(TransactionDefinition.ISOLATION_REPEATABLE_READ);
        this.snapshotTx.setReadOnly(true);
    }

    /** Suchanfrage wie im Endpunkt; Listen leer heißt „kein Filter“. */
    public record SearchQuery(
        String q,
        List<String> muscleGroups,
        List<String> equipment,
        List<String> difficulties,
        List<String> categories,
        List<String> trackingTypes,
        String language,
        int page,
        int size,
        /** Person aus dem Sicherheitskontext; ihre eigenen Übungen kommen dazu. */
        UUID ownerId
    ) {}

    public record ExercisePageDto(List<ExerciseSummaryDto> items, int page, int size, long total) {}

    /** {@code version} wechselt genau dann, wenn sich eine Übung für alle ändert (ADR 0029). */
    public record LibraryVersionDto(String version, String dataVersion, long revision, Instant updatedAt) {}

    public record LibrarySnapshotDto(String version, String dataVersion, long revision, List<ExerciseDto> exercises) {}

    /** Gesamtabzug als fertiges JSON, unkomprimiert und mit gzip, für ETag und Spiegelung (#55). */
    public record Snapshot(String version, byte[] json, byte[] gzip) {}

    public record LicenseCountDto(String license, long exercises) {}

    public record ExerciseSourceDto(String source, String name, String url, String license, long exercises, List<LicenseCountDto> licenses) {}

    @Transactional(readOnly = true)
    public ExercisePageDto search(SearchQuery query) {
        if (query.page() < 0 || query.size() < 1 || query.size() > MAX_PAGE_SIZE) {
            throw invalid();
        }
        String q = query.q() == null ? "" : ExerciseSearchText.normalize(query.q());
        var criteria = new ExerciseLibraryStore.Criteria(
            q,
            wire(MuscleGroup.class, query.muscleGroups()),
            wire(Equipment.class, query.equipment()),
            wire(Difficulty.class, query.difficulties()),
            wire(Category.class, query.categories()),
            wire(TrackingType.class, query.trackingTypes()),
            !"en".equals(query.language()),
            Math.multiplyExact(query.page(), query.size()),
            query.size(),
            query.ownerId()
        );
        ExerciseLibraryStore.Page page = store.search(criteria);
        return new ExercisePageDto(page.rows().stream().map(ExerciseSummaryDto::of).toList(), query.page(), query.size(), page.total());
    }

    /**
     * Übung für alle, auch deaktiviert oder zusammengeführt (Pläne und Historien verweisen weiter auf sie), oder eine
     * eigene Übung von {@code ownerId}; eine fremde eigene Übung gibt es nicht (404).
     */
    @Transactional(readOnly = true)
    public Optional<ExerciseDto> find(UUID id, UUID ownerId) {
        return exercises.findVisible(id, ownerId, ExerciseVisibility.PUBLIC).map(ExerciseDto::of);
    }

    @Transactional(readOnly = true)
    public LibraryVersionDto version() {
        return toDto(store.version());
    }

    /** Zähler der Bibliotheksversion (steigt mit jeder Änderung an einer Übung für alle, ADR 0029). */
    public long revision() {
        return store.version().revision();
    }

    /**
     * Eckdaten gelisteter Übungen (#85): die angegebenen und mit {@code bodyweight} alle Körpergewichtsübungen. Eigene,
     * abgelehnte, zusammengeführte und inaktive Übungen fehlen.
     */
    public List<ExerciseFactsDto> listedFacts(java.util.Collection<UUID> ids, boolean bodyweight) {
        return store
            .listedFacts(ids, bodyweight)
            .stream()
            .map(facts -> new ExerciseFactsDto(facts.id(), facts.nameDe(), facts.nameEn(), facts.equipment(), facts.movementPattern(), facts.muscleGroups()))
            .toList();
    }

    /**
     * Übungen, die die Person sieht, nach ID (#99, Werkzeuge des KI-Trainers): für alle, auch deaktivierte oder
     * zusammengeführte (Pläne und Einheiten verweisen weiter auf sie), und eigene; fremde eigene fehlen.
     */
    @Transactional(readOnly = true)
    public Map<UUID, ExerciseSummaryDto> visible(java.util.Collection<UUID> ids, UUID ownerId) {
        Map<UUID, ExerciseSummaryDto> found = new java.util.LinkedHashMap<>();
        store.visible(ids, ownerId).forEach(row -> found.put(row.id(), ExerciseSummaryDto.of(row)));
        return found;
    }

    /** Gelistete Übung für alle mit dieser Slug-ID (#99); deaktivierte, abgelehnte und eigene fehlen. */
    @Transactional(readOnly = true)
    public Optional<ExerciseSummaryDto> listedBySlug(String slug) {
        return slug == null || slug.isBlank() ? Optional.empty() : store.listedBySlug(slug.strip()).map(ExerciseSummaryDto::of);
    }

    /** Gesamtabzug der aktuellen Version, aus dem Cache, solange sich die Version nicht ändert. */
    public Snapshot snapshot() {
        String current = version().version();
        Snapshot cached = snapshots.getIfPresent(current);
        if (cached != null) {
            return cached;
        }
        Snapshot built = snapshotTx.execute(status -> build());
        snapshots.put(built.version(), built);
        return built;
    }

    private Snapshot build() {
        LibraryVersionDto version = toDto(store.version());
        List<ExerciseDto> all = store.allPublic().stream().map(ExerciseDto::of).toList();
        byte[] body = json.writeValueAsBytes(new LibrarySnapshotDto(version.version(), version.dataVersion(), version.revision(), all));
        return new Snapshot(version.version(), body, gzip(body));
    }

    @Transactional(readOnly = true)
    public List<ExerciseSourceDto> sources() {
        return store
            .sources()
            .stream()
            .map(source -> {
                List<LicenseCountDto> licenses = source
                    .exercisesByLicense()
                    .entrySet()
                    .stream()
                    .map(entry -> new LicenseCountDto(entry.getKey(), entry.getValue()))
                    .toList();
                long total = licenses.stream().mapToLong(LicenseCountDto::exercises).sum();
                return new ExerciseSourceDto(source.source(), source.name(), source.url(), source.license(), total, licenses);
            })
            .toList();
    }

    private static LibraryVersionDto toDto(ExerciseLibraryStore.Version version) {
        return new LibraryVersionDto(version.dataVersion() + "." + version.revision(), version.dataVersion(), version.revision(), version.updatedAt());
    }

    private static <E extends Enum<E> & WireValue> List<String> wire(Class<E> type, List<String> values) {
        if (values == null) {
            return List.of();
        }
        try {
            return values.stream().map(value -> WireValue.parse(type, value).wire()).distinct().toList();
        } catch (IllegalArgumentException e) {
            throw invalid();
        }
    }

    private static GymprintException invalid() {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.validation");
    }

    private static byte[] gzip(byte[] body) {
        ByteArrayOutputStream out = new ByteArrayOutputStream(body.length / 4);
        try (GZIPOutputStream zip = new GZIPOutputStream(out)) {
            zip.write(body);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return out.toByteArray();
    }
}

package app.gymprint.exercise;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.hasItems;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ReviewStatus;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseLibraryService.ExercisePageDto;
import app.gymprint.exercise.service.ExerciseLibraryService.SearchQuery;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.exercise.service.importer.ExerciseLibraryFile;
import app.gymprint.exercise.service.importer.ExerciseLibraryFile.Entry;
import app.gymprint.exercise.service.importer.ExerciseLibraryImporter;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.io.ByteArrayInputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import java.util.function.Predicate;
import java.util.zip.GZIPInputStream;
import javax.sql.DataSource;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MvcResult;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #54: Grundbestand, Import ohne Wirkung beim zweiten Mal, Suche, Filter, Version. */
class ExerciseLibraryIT extends AbstractRepositoryIT {

    private static ExerciseLibraryFile file;

    @Autowired
    private DataSource dataSource;

    @Autowired
    private ExerciseLibraryService library;

    @Autowired
    private JsonMapper json;

    @BeforeAll
    static void readFile() throws Exception {
        file = ExerciseLibraryFileTest.load();
    }

    // --- Grundbestand und Import ---

    @Test
    void afterStartTheBaseStockIsThereWithSourceLicenseAndReviewStatus() throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            assertThat(count(connection, "select count(*) from exercise where origin = 'library' and active and visibility = 'public'")).isEqualTo(1520);
            assertThat(count(connection, "select count(*) from exercise where origin = 'library' and (source is null or license is null)")).isZero();
            assertThat(count(connection, "select count(*) from exercise where origin = 'library' and review_status = 'unreviewed'")).isEqualTo(1387);
            assertThat(count(connection, "select count(*) from exercise where origin = 'library' and review_status = 'reviewed'")).isEqualTo(133);
            assertThat(count(connection, "select count(*) from exercise where origin = 'library' and difficulty is null")).isEqualTo(645);
            assertThat(count(connection, "select count(*) from exercise_source")).isEqualTo(4);
        }
        var version = library.version();
        assertThat(version.dataVersion()).isEqualTo("2026-11-13");
        assertThat(version.revision()).isPositive();
        assertThat(version.version()).isEqualTo("2026-11-13." + version.revision());

        var bench = library.find(Exercise.libraryId("ex-bench-press"), null).orElseThrow();
        assertThat(bench.slug()).isEqualTo("ex-bench-press");
        assertThat(bench.nameDe()).isEqualTo("Bankdrücken LH");
        assertThat(bench.muscleGroups().getFirst()).as("Hauptmuskelgruppe zuerst").isEqualTo(entry("ex-bench-press").muscleGroups().getFirst().wire());
        assertThat(bench.reviewStatus()).as("aus wger, ungeprüft").isEqualTo("unreviewed");
        assertThat(bench.origin()).isEqualTo("library");
        assertThat(bench.source()).isEqualTo("wger");
        assertThat(bench.license()).isEqualTo("CC-BY-SA 3.0");
        assertThat(bench.licenseAuthor()).as("CC-BY-SA verlangt den Autor").isEqualTo("sistab2");
        assertThat(library.find(Exercise.libraryId("ex-arnold"), null).orElseThrow().reviewStatus()).as("LOCALlift gilt als geprüft").isEqualTo("reviewed");
    }

    @Test
    void aSecondImportOfTheSameFileChangesNothing() throws Exception {
        long revision = library.version().revision();
        inRolledBackTransaction(connection -> {
            ExerciseLibraryImporter.Result result = new ExerciseLibraryImporter().importFile(connection, file);
            assertThat(result).isEqualTo(new ExerciseLibraryImporter.Result(0, 0, 0, 1520));
            assertThat(revision(connection)).isEqualTo(revision);
        });
    }

    @Test
    void importCreatesUpdatesAndDeactivatesBySlugAndNeverDowngradesTheReviewStatus() throws Exception {
        List<Entry> changed = new ArrayList<>(file.exercises());
        Entry bench = entry("ex-bench-press");
        Entry renamed = rename(bench, "Bankdrücken mit der Langhantel");
        changed.set(changed.indexOf(bench), new Entry(
            renamed.slug(), renamed.nameDe(), renamed.nameEn(), renamed.nameDeTranslated(), renamed.descriptionDe(), renamed.descriptionEn(),
            renamed.descriptionDeOrigin(), renamed.descriptionEnOrigin(), renamed.descriptionGap(), List.of("Flachbankdrücken"), renamed.category(), renamed.movementPattern(), renamed.equipment(), renamed.muscleGroups(),
            renamed.difficulty(), renamed.defaultTrackingType(), renamed.trackingTypes(), renamed.unilateral(), renamed.source(),
            renamed.sourceRef(), renamed.license(), renamed.licenseAuthor(), renamed.reviewStatus()
        ));
        // Geprüfte LOCALlift-Übung, die die Datei als ungeprüft führt: bleibt geprüft und zählt als unverändert
        Entry arnold = entry("ex-arnold");
        changed.set(changed.indexOf(arnold), withReviewStatus(arnold, ReviewStatus.UNREVIEWED));
        Entry removed = changed.removeLast();
        Entry added = rename(withSlug(bench, "ex-test-import-new"), "Neue Testübung");
        changed.add(added);
        ExerciseLibraryFile next = new ExerciseLibraryFile("2026-12-01", file.sources(), changed);
        long revision = library.version().revision();

        inRolledBackTransaction(connection -> {
            ExerciseLibraryImporter.Result result = new ExerciseLibraryImporter().importFile(connection, next);
            // Die neue Übung übernimmt die Beschreibung des Bankdrückens (#327) und zählt deshalb als Übung mit Text
            assertThat(result).isEqualTo(new ExerciseLibraryImporter.Result(1, 1, 1, 1518, 0, 1, 0));
            assertThat(revision(connection)).isGreaterThan(revision);
            assertThat(text(connection, "select data_version from exercise_library")).isEqualTo("2026-12-01");
            assertThat(text(connection, "select name_de from exercise where slug = 'ex-bench-press'")).isEqualTo("Bankdrücken mit der Langhantel");
            assertThat(text(connection, "select review_status from exercise where slug = 'ex-arnold'")).as("nie herabgesetzt").isEqualTo("reviewed");
            assertThat(text(connection, "select alias from exercise_alias a join exercise e on e.id = a.exercise_id where e.slug = 'ex-bench-press'"))
                .isEqualTo("Flachbankdrücken");
            assertThat(text(connection, "select search_text from exercise where slug = 'ex-bench-press'")).contains("flachbankdruecken");
            assertThat(text(connection, "select active::text from exercise where slug = '" + removed.slug() + "'")).as("deaktiviert, nicht gelöscht").isEqualTo("false");
            assertThat(text(connection, "select id::text from exercise where slug = 'ex-test-import-new'")).isEqualTo(Exercise.libraryId("ex-test-import-new").toString());

            // Dieselbe Fassung noch einmal: nichts mehr zu tun, und eine entfernte Übung kommt mit der alten Datei zurück
            long afterFirst = revision(connection);
            assertThat(new ExerciseLibraryImporter().importFile(connection, next).changed()).isFalse();
            assertThat(revision(connection)).isEqualTo(afterFirst);
            ExerciseLibraryImporter.Result back = new ExerciseLibraryImporter().importFile(connection, file);
            assertThat(back.updated()).as("Name zurück und Übung wieder aktiv").isEqualTo(2);
            assertThat(back.deactivated()).isEqualTo(1);
        });
    }

    @Test
    void sourcesMissingFromTheFileAreRemoved() throws Exception {
        ExerciseLibraryFile.Source extra = new ExerciseLibraryFile.Source("test-source", "Testquelle", null, "CC0");
        List<ExerciseLibraryFile.Source> withExtra = new ArrayList<>(file.sources());
        withExtra.add(extra);
        inRolledBackTransaction(connection -> {
            new ExerciseLibraryImporter().importFile(connection, new ExerciseLibraryFile(file.version(), withExtra, file.exercises()));
            assertThat(count(connection, "select count(*) from exercise_source")).isEqualTo(5);
            new ExerciseLibraryImporter().importFile(connection, file);
            assertThat(count(connection, "select count(*) from exercise_source")).isEqualTo(4);
            assertThat(count(connection, "select count(*) from exercise_source where source = 'test-source'")).isZero();
        });
    }

    // --- Bibliotheksversion ---

    @Test
    void theLibraryVersionChangesExactlyWhenExercisesForEveryoneChange() throws Exception {
        UUID owner = newUser().ownerId();
        inRolledBackTransaction(connection -> {
            long start = revision(connection);
            UUID bench = Exercise.libraryId("ex-bench-press");

            execute(connection, "update exercise set name_en = name_en where id = ?", bench);
            assertThat(revision(connection)).as("Update ohne Änderung").isEqualTo(start);

            execute(connection, "update exercise set unilateral = not unilateral where id = ?", bench);
            assertThat(revision(connection)).as("Übung für alle geändert").isGreaterThan(start);

            long afterUpdate = revision(connection);
            execute(connection, "update exercise_muscle_group set muscle_group = 'full_body' where exercise_id = ? and position = 0", bench);
            assertThat(revision(connection)).as("Liste einer Übung für alle geändert").isGreaterThan(afterUpdate);

            // Eigene Übung (ab #56): Anlegen und Ändern lässt die Version stehen, erst „für alle“ zählt
            UUID own = UUID.randomUUID();
            long beforeOwn = revision(connection);
            execute(
                connection,
                """
                insert into exercise (id, version, created_at, updated_at, slug, name_de, name_en, name_de_translated, category,
                    movement_pattern, equipment, default_tracking_type, unilateral, active, origin, visibility, review_status, source,
                    license, search_text, owner_id)
                values (?, 0, now(), now(), 'ex-test-own', 'Eigene', 'Own', false, 'push', 'horizontal_press', 'barbell', 'reps_weight',
                    false, true, 'member', 'private', 'unreviewed', 'member', 'eigen', 'eigene own', '%s')
                """.formatted(owner),
                own
            );
            execute(connection, "insert into exercise_muscle_group (exercise_id, position, muscle_group) values (?, 0, 'chest')", own);
            execute(connection, "update exercise set name_en = 'Own exercise' where id = ?", own);
            assertThat(revision(connection)).as("eigene Übung").isEqualTo(beforeOwn);

            execute(connection, "update exercise set visibility = 'public' where id = ?", own);
            assertThat(revision(connection)).as("für alle vorgeschlagen").isGreaterThan(beforeOwn);
        });
    }

    // --- Suche ---

    @Test
    void searchFindsBenchPressInGermanWithAndWithoutUmlautAndInEnglish() {
        for (String q : List.of("Bankdrücken", "bankdruecken", "bankdrucken", "bench press", "BENCH PRESS", "Bankdrücken LH")) {
            ExercisePageDto page = library.search(query(q));
            assertThat(page.total()).as(q).isPositive();
            assertThat(page.items()).as(q).extracting(ExerciseSummaryDto::slug).contains("ex-bench-press");
            assertThat(page.items().stream().limit(3).map(ExerciseSummaryDto::slug)).as(q + ": unter den ersten Treffern").contains("ex-bench-press");
        }
        assertThat(library.search(query("Bankdrücken LH")).items().getFirst().slug()).isEqualTo("ex-bench-press");
    }

    @Test
    void searchAnswersInUnder50Milliseconds() {
        List<String> queries = List.of("Bankdrücken", "bankdruecken", "bench press", "kniebeuge", "curl", "plank", "rudern");
        queries.forEach(q -> library.search(query(q))); // aufwärmen
        long[] durations = new long[queries.size() * 5];
        for (int i = 0; i < durations.length; i++) {
            long start = System.nanoTime();
            library.search(query(queries.get(i % queries.size())));
            durations[i] = System.nanoTime() - start;
        }
        Arrays.sort(durations);
        long medianMillis = durations[durations.length / 2] / 1_000_000;
        assertThat(medianMillis).as("Median über %d Suchen", durations.length).isLessThan(50);
    }

    @Test
    void searchUsesTheTrigramIndex() throws Exception {
        try (Connection connection = dataSource.getConnection(); PreparedStatement statement = connection.prepareStatement(
            "explain select id from exercise e where 'bankdruecken' <% e.search_text or e.search_text like '%bankdruecken%'"
        )) {
            connection.setAutoCommit(false);
            try (var off = connection.createStatement()) {
                off.execute("set local enable_seqscan = off");
            }
            StringBuilder plan = new StringBuilder();
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    plan.append(rs.getString(1)).append('\n');
                }
            }
            connection.rollback();
            assertThat(plan).contains("ix_exercise_search_text");
        }
    }

    @Test
    void filtersWorkAloneAndCombined() {
        assertFilter(new SearchQuery(null, List.of("chest"), List.of(), List.of(), List.of(), List.of(), "de", 0, 100, null), e -> e.muscleGroups().stream().anyMatch(m -> m.wire().equals("chest")));
        assertFilter(new SearchQuery(null, List.of(), List.of("barbell"), List.of(), List.of(), List.of(), "de", 0, 100, null), e -> e.equipment().wire().equals("barbell"));
        assertFilter(new SearchQuery(null, List.of(), List.of(), List.of("beginner"), List.of(), List.of(), "de", 0, 100, null), e -> e.difficulty() != null && e.difficulty().wire().equals("beginner"));
        assertFilter(new SearchQuery(null, List.of(), List.of(), List.of(), List.of("push"), List.of(), "de", 0, 100, null), e -> e.category().wire().equals("push"));
        assertFilter(new SearchQuery(null, List.of(), List.of(), List.of(), List.of(), List.of("hold_time"), "de", 0, 100, null), e -> e.trackingTypes().stream().anyMatch(t -> t.wire().equals("hold_time")));
        // Mehrere Werte eines Filters: oder
        assertFilter(new SearchQuery(null, List.of("biceps", "triceps"), List.of(), List.of(), List.of(), List.of(), "de", 0, 100, null), e -> e.muscleGroups().stream().anyMatch(m -> m.wire().equals("biceps") || m.wire().equals("triceps")));
        // Kombiniert: und
        assertFilter(
            new SearchQuery(null, List.of("chest"), List.of("barbell", "dumbbell"), List.of("beginner"), List.of("push"), List.of("reps_weight"), "de", 0, 100, null),
            e ->
                e.muscleGroups().stream().anyMatch(m -> m.wire().equals("chest")) &&
                List.of("barbell", "dumbbell").contains(e.equipment().wire()) &&
                e.difficulty() != null &&
                e.difficulty().wire().equals("beginner") &&
                e.category().wire().equals("push") &&
                e.trackingTypes().stream().anyMatch(t -> t.wire().equals("reps_weight"))
        );
        // Freitext und Filter zusammen
        ExercisePageDto benchWithBarbell = library.search(new SearchQuery("bankdrücken", List.of(), List.of("barbell"), List.of(), List.of(), List.of(), "de", 0, 100, null));
        assertThat(benchWithBarbell.items()).isNotEmpty().allSatisfy(item -> assertThat(item.equipment()).isEqualTo("barbell"));
        assertThat(benchWithBarbell.items()).extracting(ExerciseSummaryDto::slug).contains("ex-bench-press").doesNotContain("ex-machine-bench-press");
    }

    @Test
    void resultsArePagedAndSortedByName() {
        ExercisePageDto first = library.search(new SearchQuery(null, List.of(), List.of(), List.of(), List.of(), List.of(), "en", 0, 20, null));
        ExercisePageDto second = library.search(new SearchQuery(null, List.of(), List.of(), List.of(), List.of(), List.of(), "en", 1, 20, null));
        assertThat(first.total()).isEqualTo(second.total()).isGreaterThanOrEqualTo(1520);
        assertThat(first.items()).hasSize(20);
        assertThat(first.items()).extracting(ExerciseSummaryDto::slug).doesNotContainAnyElementsOf(second.items().stream().map(ExerciseSummaryDto::slug).toList());
        ExercisePageDto beyond = library.search(new SearchQuery(null, List.of(), List.of(), List.of(), List.of(), List.of(), "en", 1000, 20, null));
        assertThat(beyond.items()).isEmpty();
        assertThat(beyond.total()).isEqualTo(first.total());
    }

    // --- Endpunkte ---

    @Test
    void searchEndpointValidatesItsParameters() throws Exception {
        TestUser user = newUser();
        mockMvc
            .perform(get("/api/exercises").param("q", "bench press").param("muscle", "chest").param("size", "5").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.size").value(5))
            .andExpect(jsonPath("$.items[0].slug").exists())
            .andExpect(jsonPath("$.items[0].descriptionEn").doesNotExist());
        for (String[] param : List.of(
            new String[] { "muscle", "brust" },
            new String[] { "trackingType", "REPS_WEIGHT" },
            new String[] { "size", "101" },
            new String[] { "page", "-1" },
            new String[] { "lang", "fr" },
            new String[] { "q", "x".repeat(101) }
        )) {
            mockMvc.perform(get("/api/exercises").param(param[0], param[1]).with(user.login())).andExpect(status().isBadRequest());
        }
        mockMvc.perform(get("/api/exercises").with(newUserWithoutConsent().login())).andExpect(status().isForbidden());
        mockMvc.perform(get("/api/exercises")).andExpect(status().isUnauthorized());
    }

    @Test
    void detailShowsExercisesForEveryoneAndUnknownIdsAreNotFound() throws Exception {
        TestUser user = newUser();
        mockMvc
            .perform(get("/api/exercises/{id}", Exercise.libraryId("ex-bench-press")).with(user.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.slug").value("ex-bench-press"))
            .andExpect(jsonPath("$.license").value("CC-BY-SA 3.0"))
            .andExpect(jsonPath("$.licenseAuthor").value("sistab2"));
        mockMvc
            .perform(get("/api/exercises/{id}", UUID.randomUUID()).with(user.login()))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.errorKey").value("error.notFound"));
    }

    @Test
    void libraryDumpIsCompressedAndAnsweredWith304ForTheCurrentVersion() throws Exception {
        TestUser user = newUser();
        String version = json
            .readTree(mockMvc.perform(get("/api/exercises/library-version").with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString())
            .get("version")
            .asString();

        MvcResult zipped = mockMvc
            .perform(get("/api/exercises/library").header(HttpHeaders.ACCEPT_ENCODING, "gzip, br").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.ETAG, "\"" + version + "\""))
            .andExpect(header().string(HttpHeaders.CONTENT_ENCODING, "gzip"))
            .andReturn();
        byte[] compressed = zipped.getResponse().getContentAsByteArray();
        JsonNode dump;
        try (GZIPInputStream input = new GZIPInputStream(new ByteArrayInputStream(compressed))) {
            byte[] raw = input.readAllBytes();
            assertThat(compressed.length).as("komprimiert").isLessThan(raw.length / 3);
            dump = json.readTree(raw);
        }
        assertThat(dump.get("version").asString()).isEqualTo(version);
        assertThat(dump.get("exercises").size()).isGreaterThanOrEqualTo(1520);
        assertThat(dump.get("exercises").get(0).has("descriptionEn")).isTrue();

        mockMvc
            .perform(get("/api/exercises/library").header(HttpHeaders.IF_NONE_MATCH, "\"" + version + "\"").with(user.login()))
            .andExpect(status().isNotModified());
        mockMvc
            .perform(get("/api/exercises/library").header(HttpHeaders.IF_NONE_MATCH, "\"2000-01-01.1\"").with(user.login()))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(HttpHeaders.CONTENT_ENCODING));
    }

    @Test
    void sourcesNameEveryLicenseWithItsExercises() throws Exception {
        mockMvc
            .perform(get("/api/exercises/sources").with(newUser().login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$[0].source").value("locallift"))
            .andExpect(jsonPath("$[1].source").value("free-exercise-db"))
            .andExpect(jsonPath("$[1].url").value("https://github.com/yuhonas/free-exercise-db"))
            .andExpect(jsonPath("$[2].source").value("wger"))
            .andExpect(jsonPath("$[2].licenses[*].license").value(hasItems("CC-BY-SA 4.0", "CC-BY-SA 3.0", "CC0")))
            .andExpect(jsonPath("$[2].exercises").value(534));
    }

    // --- Hilfen ---

    private static SearchQuery query(String q) {
        return new SearchQuery(q, List.of(), List.of(), List.of(), List.of(), List.of(), "de", 0, 30, null);
    }

    /** Liefert die Suche alle und nur die Übungen der Datei, die die Bedingung erfüllen? */
    private void assertFilter(SearchQuery query, Predicate<Entry> expected) {
        List<String> expectedSlugs = file.exercises().stream().filter(expected).map(Entry::slug).sorted().toList();
        assertThat(expectedSlugs).as("Testdaten").isNotEmpty();
        List<String> found = new ArrayList<>();
        ExercisePageDto page;
        int index = 0;
        do {
            page = library.search(new SearchQuery(query.q(), query.muscleGroups(), query.equipment(), query.difficulties(), query.categories(), query.trackingTypes(), "de", index++, 100, null));
            // Übungen anderer Tests (Import, Vorschläge von Mitgliedern aus #56) zählen nicht zum Grundbestand
            page.items().stream().filter(item -> "library".equals(item.origin())).forEach(item -> found.add(item.slug()));
        } while (!page.items().isEmpty());
        List<String> library = found.stream().filter(slug -> !slug.startsWith("ex-test-")).sorted().toList();
        assertThat(library).as(query.toString()).isEqualTo(expectedSlugs);
    }

    private static Entry entry(String slug) {
        return file.exercises().stream().filter(e -> e.slug().equals(slug)).findFirst().orElseThrow();
    }

    private static Entry rename(Entry e, String nameDe) {
        return new Entry(e.slug(), nameDe, e.nameEn(), e.nameDeTranslated(), e.descriptionDe(), e.descriptionEn(), e.descriptionDeOrigin(), e.descriptionEnOrigin(), e.descriptionGap(), e.aliases(), e.category(), e.movementPattern(),
            e.equipment(), e.muscleGroups(), e.difficulty(), e.defaultTrackingType(), e.trackingTypes(), e.unilateral(), e.source(), e.sourceRef(), e.license(),
            e.licenseAuthor(), e.reviewStatus());
    }

    private static Entry withReviewStatus(Entry e, ReviewStatus status) {
        return new Entry(e.slug(), e.nameDe(), e.nameEn(), e.nameDeTranslated(), e.descriptionDe(), e.descriptionEn(), e.descriptionDeOrigin(), e.descriptionEnOrigin(), e.descriptionGap(), e.aliases(), e.category(), e.movementPattern(),
            e.equipment(), e.muscleGroups(), e.difficulty(), e.defaultTrackingType(), e.trackingTypes(), e.unilateral(), e.source(), e.sourceRef(), e.license(),
            e.licenseAuthor(), status);
    }

    private static Entry withSlug(Entry e, String slug) {
        return new Entry(slug, e.nameDe(), e.nameEn(), e.nameDeTranslated(), e.descriptionDe(), e.descriptionEn(), e.descriptionDeOrigin(), e.descriptionEnOrigin(), e.descriptionGap(), e.aliases(), e.category(), e.movementPattern(),
            e.equipment(), e.muscleGroups(), e.difficulty(), e.defaultTrackingType(), e.trackingTypes(), e.unilateral(), e.source(), e.sourceRef(), e.license(),
            e.licenseAuthor(), e.reviewStatus());
    }

    @FunctionalInterface
    private interface SqlWork {
        void run(Connection connection) throws Exception;
    }

    /** Änderungen am gemeinsamen Bestand nur in einer Transaktion, die am Ende zurückgerollt wird. */
    private void inRolledBackTransaction(SqlWork work) throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                work.run(connection);
            } finally {
                connection.rollback();
                connection.setAutoCommit(true);
            }
        }
    }

    private static long revision(Connection connection) throws SQLException {
        return count(connection, "select revision from exercise_library where id = 1");
    }

    private static long count(Connection connection, String sql) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(sql); ResultSet rs = statement.executeQuery()) {
            rs.next();
            return rs.getLong(1);
        }
    }

    private static String text(Connection connection, String sql) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(sql); ResultSet rs = statement.executeQuery()) {
            assertThat(rs.next()).as(sql).isTrue();
            return rs.getString(1);
        }
    }

    private static void execute(Connection connection, String sql, UUID id) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setObject(1, id);
            statement.executeUpdate();
        }
    }
}

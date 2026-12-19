package app.gymprint.exercise;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseSyncHandler;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Akzeptanzkriterien aus #57 auf dem Server: Prüfliste mit Freigeben, Korrigieren, Zusammenführen und Ablehnen, Pflege
 * der Übungen für alle und Import einer neuen Fassung der Übungsdatei mit Vorschau. Das Umhängen prüft echte Pläne
 * (Modul {@code plan}, #58/#59) über die Synchronisation; {@link FakeMergeParticipant} steht für ein weiteres Modul,
 * dessen Umhängen scheitern kann.
 */
class ExerciseAdminIT extends AbstractRepositoryIT {

    private static final String BASE = "/api/admin/exercises";

    @Autowired
    private JsonMapper json;

    @Autowired
    private ExerciseLibraryService library;

    @Autowired
    private FakeExerciseUsage usage;

    @Autowired
    private FakeMergeParticipant plans;

    @Autowired
    private AdminAuditService audit;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void onlyAdminsReachTheExerciseAdministration() throws Exception {
        TestUser user = newUser();
        mockMvc.perform(get(BASE + "/review").with(user.login())).andExpect(status().isForbidden());
        mockMvc.perform(get(BASE + "/imports").with(user.login())).andExpect(status().isForbidden());
        mockMvc
            .perform(post(BASE + "/imports").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{}"))
            .andExpect(status().isForbidden());
        mockMvc.perform(get(BASE + "/review")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/admin/audit").with(user.login())).andExpect(status().isForbidden());

        // Private Übungen sind auch für die Administration nicht erreichbar
        UUID own = createOwn(user, "Privat " + UUID.randomUUID());
        TestUser admin = newUser();
        mockMvc.perform(get(BASE + "/{id}", own).with(admin(admin))).andExpect(status().isNotFound());
    }

    @Test
    void aProposalAppearsInTheReviewListAndCanBeApprovedAndCorrected() throws Exception {
        TestUser sportler1 = newUser();
        TestUser admin = newUser();
        UUID rarely = propose(sportler1, "Selten " + UUID.randomUUID());
        UUID often = propose(sportler1, "Oft " + UUID.randomUUID());
        usage.setCount(often, 12);

        JsonNode review = read(mockMvc.perform(get(BASE + "/review").with(admin(admin))).andExpect(status().isOk()));
        List<String> ids = review.valueStream().map(item -> item.get("item").get("exercise").get("id").asString()).toList();
        assertThat(ids).contains(rarely.toString(), often.toString());
        assertThat(ids.indexOf(often.toString())).as("häufig verwendete zuerst").isLessThan(ids.indexOf(rarely.toString()));
        JsonNode item = review.valueStream().filter(node -> node.get("item").get("exercise").get("id").asString().equals(often.toString())).findFirst().orElseThrow();
        assertThat(item.get("kind").asString()).isEqualTo("exercise");
        assertThat(item.get("item").get("uses").asLong()).isEqualTo(12);
        assertThat(item.get("item").get("memberOwned").asBoolean()).isTrue();
        assertThat(item.get("item").get("proposedAt").isNull()).isFalse();
        assertThat(item.toString()).as("wer vorgeschlagen hat, steht nie darin").doesNotContain(sportler1.ownerId().toString());
        mockMvc
            .perform(get("/api/admin/overview").with(admin(admin)))
            .andExpect(jsonPath("$.areas[?(@.key == 'review')]").exists())
            .andExpect(jsonPath("$.areas[?(@.key == 'exercises')]").exists());
        long open = read(mockMvc.perform(get("/api/admin/overview").with(admin(admin)))).get("areas").valueStream()
            .filter(area -> area.get("key").asString().equals("review"))
            .findFirst()
            .orElseThrow()
            .get("openItems")
            .asLong();
        assertThat(open).isGreaterThanOrEqualTo(2);

        // Freigeben
        String versionBefore = library.version().version();
        long version = adminVersion(admin, rarely);
        mockMvc
            .perform(post(BASE + "/{id}/approve", rarely).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + version + "}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.exercise.reviewStatus").value("reviewed"));
        assertThat(library.version().version()).isNotEqualTo(versionBefore);
        assertThat(read(mockMvc.perform(get(BASE + "/review").with(admin(admin)))).toString()).doesNotContain(rarely.toString());
        // Veralteter Stand
        mockMvc
            .perform(post(BASE + "/{id}/reject", rarely).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + version + "}"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.conflict"));

        // Korrigieren und freigeben: die Person erfährt es auf ihren Geräten
        version = adminVersion(admin, often);
        Map<String, Object> correction = new LinkedHashMap<>();
        correction.put("nameDe", "Korrigiert " + often);
        correction.put("muscleGroups", List.of("lats", "upper_back"));
        mockMvc
            .perform(
                put(BASE + "/{id}", often)
                    .with(admin(admin))
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("version", version, "fields", correction, "approve", true)))
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.exercise.nameDe").value("Korrigiert " + often))
            .andExpect(jsonPath("$.exercise.muscleGroups[0]").value("lats"))
            .andExpect(jsonPath("$.exercise.reviewStatus").value("reviewed"))
            .andExpect(jsonPath("$.curated").value(false));
        JsonNode changes = read(mockMvc.perform(get("/api/sync/changes").param("since", "0").with(sportler1.login())));
        assertThat(changes.get("changes").valueStream().filter(change -> change.get("id").asString().equals(often.toString())).toList())
            .last()
            .satisfies(change -> {
                assertThat(change.get("data").get("nameDe").asString()).isEqualTo("Korrigiert " + often);
                assertThat(change.get("data").get("reviewStatus").asString()).isEqualTo("reviewed");
            });

        // Ungültige Korrektur
        mockMvc
            .perform(
                put(BASE + "/{id}", often)
                    .with(admin(admin))
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("version", adminVersion(admin, often), "fields", Map.of("visibility", "private"))))
            )
            .andExpect(status().isBadRequest());

        assertThat(audit.list(often, 10)).extracting(event -> event.action()).contains("exercise.correctAndApprove");
        assertThat(audit.list(rarely, 10))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.action()).isEqualTo("exercise.approve");
                assertThat(event.actorId()).isEqualTo(admin.ownerId());
            });
        usage.setCount(often, 0);
    }

    @Test
    void mergingReassignsAllReferencesInOneTransactionAndLeavesTheOldExerciseReadable() throws Exception {
        TestUser sportler1 = newUser();
        TestUser admin = newUser();
        UUID duplicate = propose(sportler1, "Doppelt " + UUID.randomUUID());
        UUID older = propose(sportler1, "Älter " + UUID.randomUUID());
        UUID target = Exercise.libraryId("ex-bench-press");
        String planA = "plan-" + UUID.randomUUID();
        String planB = "plan-" + UUID.randomUUID();
        plans.reference(planA, duplicate);
        plans.reference(planB, duplicate);
        // Echter Plan über die Synchronisation: eine Planübung auf „duplicate“, eine auf „older“
        UUID realPlan = UUID.randomUUID();
        UUID onDuplicate = UUID.randomUUID();
        UUID onOlder = UUID.randomUUID();
        long createdVersion = pushPlan(sportler1, realPlan, Map.of(onDuplicate, duplicate, onOlder, older));

        // Erst „older“ in „duplicate“, dann „duplicate“ in das Ziel: beide zeigen danach direkt auf das Ziel
        merge(admin, older, duplicate).andExpect(status().isOk()).andExpect(jsonPath("$.reassigned").value(1));
        assertThat(planExercise(onOlder)).isEqualTo(duplicate);

        // Scheitert ein Modul, bleibt alles beim Alten, auch im echten Plan
        long beforeFailure = planVersion(realPlan);
        plans.failOn(duplicate);
        merge(admin, duplicate, target).andExpect(status().isInternalServerError());
        assertThat(plans.referenceOf(planA)).isEqualTo(duplicate);
        assertThat(planExercise(onDuplicate)).isEqualTo(duplicate);
        assertThat(planExercise(onOlder)).isEqualTo(duplicate);
        assertThat(planVersion(realPlan)).isEqualTo(beforeFailure);
        mockMvc.perform(get(BASE + "/{id}", duplicate).with(admin(admin))).andExpect(jsonPath("$.exercise.reviewStatus").value("unreviewed"));

        merge(admin, duplicate, target)
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.merged.exercise.reviewStatus").value("merged"))
            .andExpect(jsonPath("$.merged.exercise.mergedIntoId").value(target.toString()))
            .andExpect(jsonPath("$.reassigned").value(4));
        assertThat(plans.referenceOf(planA)).isEqualTo(target);
        assertThat(plans.referenceOf(planB)).isEqualTo(target);

        // Der echte Plan zeigt auf das Ziel, hat eine neue Version und kommt so über die Änderungsfolge auf alle Geräte
        assertThat(planExercise(onDuplicate)).isEqualTo(target);
        assertThat(planExercise(onOlder)).isEqualTo(target);
        assertThat(planVersion(realPlan)).isGreaterThan(beforeFailure).isGreaterThan(createdVersion);
        JsonNode synced = lastPlanChange(sportler1, realPlan);
        assertThat(synced.get("data").get("version").asLong()).isEqualTo(planVersion(realPlan));
        assertThat(synced.get("data").get("exercises"))
            .extracting(exercise -> exercise.get("exerciseId").asString())
            .containsOnly(target.toString());

        // Lesbar für Pläne und Historie, aber nicht mehr in der Suche; der Gesamtabzug nennt das Ziel
        TestUser other = newUser();
        mockMvc
            .perform(get("/api/exercises/{id}", duplicate).with(other.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.mergedIntoId").value(target.toString()));
        mockMvc
            .perform(get("/api/exercises/{id}", older).with(other.login()))
            .andExpect(jsonPath("$.mergedIntoId").value(target.toString()));
        assertThat(read(mockMvc.perform(get("/api/exercises").param("q", "doppelt").with(other.login()))).toString()).doesNotContain(duplicate.toString());
        String snapshot = new String(library.snapshot().json(), StandardCharsets.UTF_8);
        assertThat(snapshot).contains(duplicate.toString());

        // Nicht in sich selbst, nicht in eine zusammengeführte, nicht zweimal
        merge(admin, target, target).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.exercise.mergeTarget"));
        UUID another = propose(sportler1, "Noch eine " + UUID.randomUUID());
        merge(admin, another, duplicate).andExpect(status().isConflict()).andExpect(jsonPath("$.errorKey").value("error.exercise.mergeTarget"));
        assertThat(audit.list(duplicate, 10)).extracting(event -> event.action()).containsExactly("exercise.merge");
    }

    @Test
    void aRejectedProposalStaysWithItsCreatorOnly() throws Exception {
        TestUser sportler1 = newUser();
        TestUser admin = newUser();
        UUID id = propose(sportler1, "Abgelehnt " + UUID.randomUUID());
        long version = adminVersion(admin, id);
        mockMvc
            .perform(post(BASE + "/{id}/reject", id).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + version + "}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.exercise.reviewStatus").value("rejected"))
            .andExpect(jsonPath("$.exercise.visibility").value("private"));

        mockMvc
            .perform(get("/api/exercises/{id}", id).with(sportler1.login()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.visibility").value("private"))
            .andExpect(jsonPath("$.reviewStatus").value("rejected"));
        expectNotFoundForOtherUser(get("/api/exercises/{id}", id));
        assertThat(new String(library.snapshot().json(), StandardCharsets.UTF_8)).doesNotContain(id.toString());

        // Als eigene Übung wieder änderbar, aber nicht noch einmal vorschlagbar
        JsonNode changed = pushOne(sportler1, op(id, "UPDATE", Map.of("nameDe", "Meine Variante " + id), Instant.now()));
        assertThat(changed.get("status").asString()).as(changed.toString()).isEqualTo("APPLIED");
        mockMvc
            .perform(post("/api/exercises/{id}/proposal", id).with(sportler1.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"ignoreSimilar\":true}"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.exercise.rejected"));
        mockMvc.perform(get(BASE + "/{id}", id).with(admin(admin))).andExpect(status().isNotFound());
    }

    @Test
    void globalExercisesAreCreatedChangedAndDeactivatedButStayReadable() throws Exception {
        TestUser admin = newUser();
        TestUser sportler = newUser();
        String name = "Admin-Übung " + UUID.randomUUID();
        JsonNode created = read(
            mockMvc
                .perform(
                    post(BASE).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("fields", fields(name, "Admin exercise"))))
                )
                .andExpect(status().isCreated())
        );
        UUID id = UUID.fromString(created.get("exercise").get("id").asString());
        try {
            assertThat(created.get("exercise").get("origin").asString()).isEqualTo("library");
            assertThat(created.get("exercise").get("reviewStatus").asString()).isEqualTo("reviewed");
            assertThat(created.get("curated").asBoolean()).isTrue();
            assertThat(read(mockMvc.perform(get("/api/exercises").param("q", name).with(sportler.login()))).toString()).contains(id.toString());

            String before = library.version().version();
            mockMvc
                .perform(
                    post(BASE + "/{id}/deactivate", id).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + adminVersion(admin, id) + "}")
                )
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.exercise.active").value(false));
            assertThat(library.version().version()).isNotEqualTo(before);
            assertThat(read(mockMvc.perform(get("/api/exercises").param("q", name).with(sportler.login()))).toString()).as("nicht mehr auswählbar").doesNotContain(id.toString());
            mockMvc.perform(get("/api/exercises/{id}", id).with(sportler.login())).andExpect(status().isOk()).andExpect(jsonPath("$.active").value(false));
            assertThat(new String(library.snapshot().json(), StandardCharsets.UTF_8)).as("bleibt im Gesamtabzug für Pläne und Historie").contains(id.toString());

            mockMvc
                .perform(
                    post(BASE + "/{id}/activate", id).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + adminVersion(admin, id) + "}")
                )
                .andExpect(jsonPath("$.exercise.active").value(true));
            assertThat(audit.list(id, 10)).extracting(event -> event.action()).containsExactly("exercise.activate", "exercise.deactivate", "exercise.create");
        } finally {
            // Gemeinsamer Container: Zählungen des Grundbestands in ExerciseLibraryIT nicht verfälschen
            jdbc.update("delete from exercise where id = ?", id);
        }
    }

    @Test
    void aNewVersionOfTheExerciseFileIsImportedWithAPreviewWhoseNumbersMatchTheResult() throws Exception {
        TestUser admin = newUser();
        byte[] original = Files.readAllBytes(Path.of("docs/daten/uebungen-grundbestand.json"));
        ObjectNode file = (ObjectNode) json.readTree(original);
        ArrayNode exercises = (ArrayNode) file.get("exercises");
        UUID corrected = Exercise.libraryId("ex-arnold");
        String addedSlug = "ex-test-admin-import-" + UUID.randomUUID().toString().substring(0, 8);
        String removedSlug = exercises.get(exercises.size() - 1).get("id").asString();
        try {
            // Korrektur der Administration an einer Übung des Grundbestands: übersteht den Import
            mockMvc
                .perform(
                    put(BASE + "/{id}", corrected)
                        .with(admin(admin))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("version", adminVersion(admin, corrected), "fields", Map.of("nameDe", "Arnold Press (korrigiert)"))))
                )
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.curated").value(true));

            for (JsonNode node : exercises) {
                if (node.get("id").asString().equals("ex-bench-press")) {
                    ((ObjectNode) node).put("nameDe", "Bankdrücken mit der Langhantel");
                }
                if (node.get("id").asString().equals("ex-arnold")) {
                    ((ObjectNode) node).put("nameDe", "Arnold-Drücken aus der Datei");
                }
            }
            ObjectNode added = (ObjectNode) exercises.get(0).deepCopy();
            added.put("id", addedSlug);
            added.put("nameDe", "Neue Übung aus dem Import");
            exercises.remove(exercises.size() - 1);
            exercises.add(added);
            file.put("version", "2026-12-01");

            JsonNode preview = read(
                mockMvc
                    .perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsBytes(file)))
                    .andExpect(status().isCreated())
            );
            assertThat(preview.get("status").asString()).isEqualTo("previewed");
            assertThat(preview.get("preview").get("created").asInt()).isEqualTo(1);
            assertThat(preview.get("preview").get("updated").asInt()).isEqualTo(1);
            assertThat(preview.get("preview").get("deactivated").asInt()).isEqualTo(1);
            assertThat(preview.get("preview").get("kept").asInt()).isEqualTo(1);
            assertThat(preview.get("samples").get("created").get(0).get("slug").asString()).isEqualTo(addedSlug);
            assertThat(preview.get("samples").get("deactivated").get(0).get("slug").asString()).isEqualTo(removedSlug);
            assertThat(preview.get("samples").get("kept").get(0).get("slug").asString()).isEqualTo("ex-arnold");
            assertThat(library.version().dataVersion()).as("Vorschau schreibt nichts").isEqualTo("2026-11-13");
            assertThat(jdbc.queryForObject("select count(*) from exercise where slug = ?", Long.class, addedSlug)).isZero();

            String id = preview.get("id").asString();
            JsonNode result = read(mockMvc.perform(post(BASE + "/imports/{id}/execute", id).with(admin(admin)).with(csrf())).andExpect(status().isOk()));
            assertThat(result.get("status").asString()).isEqualTo("executed");
            assertThat(result.get("result")).isEqualTo(preview.get("preview"));
            assertThat(library.version().dataVersion()).isEqualTo("2026-12-01");
            assertThat(jdbc.queryForObject("select name_de from exercise where slug = 'ex-bench-press'", String.class)).isEqualTo("Bankdrücken mit der Langhantel");
            assertThat(jdbc.queryForObject("select name_de from exercise where id = ?", String.class, corrected)).as("Korrektur bleibt").isEqualTo("Arnold Press (korrigiert)");
            assertThat(jdbc.queryForObject("select active from exercise where slug = ?", Boolean.class, removedSlug)).isFalse();
            assertThat(jdbc.queryForObject("select content is null from exercise_import where id = ?::uuid", Boolean.class, id)).isTrue();

            mockMvc.perform(post(BASE + "/imports/{id}/execute", id).with(admin(admin)).with(csrf())).andExpect(status().isConflict());
            JsonNode log = read(mockMvc.perform(get(BASE + "/imports").with(admin(admin))));
            assertThat(log.get(0).get("id").asString()).isEqualTo(id);
            assertThat(log.get(0).get("executedBy").asString()).isEqualTo(admin.ownerId().toString());
            assertThat(audit.list(UUID.fromString(id), 10)).extracting(event -> event.action()).containsExactly("exercise.import", "exercise.importPreview");

            // Seit der Vorschau geändert: Ausführen lehnt ab, nichts wird geschrieben
            JsonNode stale = read(
                mockMvc
                    .perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(original))
                    .andExpect(status().isCreated())
            );
            assertThat(stale.get("olderThanCurrent").asBoolean()).isTrue();
            // Jemand aktiviert zwischendurch die entfernte Übung wieder: eine Aktualisierung weniger als in der Vorschau
            jdbc.update("update exercise set active = true where slug = ?", removedSlug);
            mockMvc
                .perform(post(BASE + "/imports/{id}/execute", stale.get("id").asString()).with(admin(admin)).with(csrf()))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.errorKey").value("error.exercise.importOutdated"));
            assertThat(library.version().dataVersion()).isEqualTo("2026-12-01");
            mockMvc.perform(post(BASE + "/imports/{id}/discard", stale.get("id").asString()).with(admin(admin)).with(csrf())).andExpect(jsonPath("$.status").value("discarded"));

            // Ungültige Dateien
            mockMvc
                .perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":\"x\",\"exercises\":[]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorKey").value("error.exercise.importInvalid"));
            mockMvc
                .perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("kein json"))
                .andExpect(status().isBadRequest());
        } finally {
            // Gemeinsamer Container: Grundbestand wiederherstellen (die Korrektur zuerst freigeben, damit der Import sie zurücksetzt)
            jdbc.update("update exercise set curated_at = null where id = ?", corrected);
            JsonNode restore = read(
                mockMvc.perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(original))
            );
            mockMvc.perform(post(BASE + "/imports/{id}/execute", restore.get("id").asString()).with(admin(admin)).with(csrf())).andExpect(status().isOk());
            jdbc.update("delete from exercise where slug = ?", addedSlug);
            assertThat(library.version().dataVersion()).isEqualTo("2026-11-13");
        }
    }

    /**
     * #104: Texte des Stapellaufs kommen mit Herkunft über den Import, stehen nach Nutzung in der Prüfliste
     * „Beschreibungen“, Freigeben, Bearbeiten und Verwerfen wirken sofort, und ein späterer Import überschreibt sie nicht.
     */
    @Test
    void automaticDescriptionsAreReviewedByUsageAndSurviveALaterImport() throws Exception {
        TestUser admin = newUser();
        byte[] original = Files.readAllBytes(Path.of("docs/daten/uebungen-grundbestand.json"));
        List<String> slugs = List.of("ex-3-4-sit-up", "ex-90-90-hamstring", "ex-3d-lunge-warmup", "ex-abduction-while-standing");
        UUID translated = Exercise.libraryId("ex-3-4-sit-up");
        UUID discarded = Exercise.libraryId("ex-90-90-hamstring");
        UUID generated = Exercise.libraryId("ex-3d-lunge-warmup");
        UUID ambiguous = Exercise.libraryId("ex-abduction-while-standing");
        // Der Grundbestand bringt selbst generierte Texte mit (#327); nach dem Test muss wieder genau dieser Stand gelten
        long automaticBefore = automaticDescriptions();
        try {
            ObjectNode file = withDescriptions(original, "2026-12-02", "Leg dich auf den Rücken.", "Setz dich in die 90-90-Position.", "Mach einen Ausfallschritt.", "Step into a lunge.");
            JsonNode preview = read(
                mockMvc
                    .perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsBytes(file)))
                    .andExpect(status().isCreated())
            );
            assertThat(preview.get("preview").get("updated").asInt()).isEqualTo(4);
            assertThat(preview.get("preview").get("descriptions").asInt()).isEqualTo(4);
            assertThat(preview.get("preview").get("conflicts").asInt()).isZero();
            assertThat(preview.get("samples").get("descriptions")).hasSize(4);
            mockMvc.perform(post(BASE + "/imports/{id}/execute", preview.get("id").asString()).with(admin(admin)).with(csrf())).andExpect(status().isOk());

            // Herkunft in der Bibliothek (Spiegel der Geräte): ungeprüft bis zur Freigabe
            JsonNode sitUp = read(mockMvc.perform(get(BASE + "/{id}", translated).with(admin(admin)))).get("exercise");
            assertThat(sitUp.get("descriptionDeOrigin").asString()).isEqualTo("translated");
            assertThat(sitUp.get("descriptionDeReviewed").asBoolean()).isFalse();
            assertThat(sitUp.get("descriptionEnOrigin").asString()).isEqualTo("source");

            // Prüfliste nach Nutzung
            usage.setCount(generated, 9);
            usage.setCount(translated, 3);
            // Ohne Verwendung stünde die Übung zwischen über tausend gleichrangigen und fiele hinter MAX_REVIEW_ITEMS
            usage.setCount(ambiguous, 1);
            JsonNode list = read(mockMvc.perform(get(BASE + "/descriptions").with(admin(admin))).andExpect(status().isOk()));
            assertThat(list.get("total").asInt()).isGreaterThanOrEqualTo(4);
            // Andere Tests im gemeinsamen Container hinterlassen Verwendungen: nur die Reihenfolge der eigenen prüfen
            List<String> order = new java.util.ArrayList<>();
            list.get("items").forEach(entry -> {
                String id = entry.get("exercise").get("id").asString();
                if (id.equals(generated.toString()) || id.equals(translated.toString())) {
                    order.add(id);
                }
            });
            assertThat(order).containsExactly(generated.toString(), translated.toString());
            assertThat(item(list, generated).get("unreviewed").toString()).isEqualTo("[\"de\",\"en\"]");
            JsonNode gap = item(list, ambiguous);
            assertThat(gap.get("gap").asString()).isEqualTo("ambiguous");
            assertThat(gap.get("missing").toString()).isEqualTo("[\"de\",\"en\"]");

            // Freigeben, Bearbeiten, Verwerfen
            mockMvc
                .perform(post(BASE + "/{id}/descriptions/de/approve", translated).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(version(admin, translated)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.exercise.descriptionDeReviewed").value(true));
            mockMvc
                .perform(post(BASE + "/{id}/descriptions/de/approve", translated).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(version(admin, translated)))
                .andExpect(status().isConflict());
            mockMvc
                .perform(post(BASE + "/{id}/descriptions/en/discard", translated).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(version(admin, translated)))
                .andExpect(status().isConflict());
            mockMvc
                .perform(
                    put(BASE + "/{id}/descriptions/en", generated)
                        .with(admin(admin))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("version", adminVersion(admin, generated), "text", "  Step forward into a lunge.  ")))
                )
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.exercise.descriptionEn").value("Step forward into a lunge."))
                .andExpect(jsonPath("$.exercise.descriptionEnOrigin").value("edited"))
                .andExpect(jsonPath("$.curated").value(false));
            mockMvc
                .perform(post(BASE + "/{id}/descriptions/de/discard", discarded).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(version(admin, discarded)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.exercise.descriptionDe").isEmpty());
            mockMvc
                .perform(post(BASE + "/{id}/descriptions/fr/approve", translated).with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(version(admin, translated)))
                .andExpect(status().isNotFound());
            mockMvc
                .perform(
                    put(BASE + "/{id}/descriptions/de", generated)
                        .with(admin(admin))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("version", adminVersion(admin, generated), "text", " ")))
                )
                .andExpect(status().isBadRequest());
            assertThat(audit.list(translated, 10)).extracting(event -> event.action()).contains("exercise.descriptionApprove");
            JsonNode after = read(mockMvc.perform(get(BASE + "/descriptions").with(admin(admin))));
            assertThat(item(after, translated)).as("geprüft").isNull();
            assertThat(item(after, discarded)).as("entschieden: es gilt der englische Text").isNull();
            assertThat(item(after, generated).get("unreviewed").toString()).isEqualTo("[\"de\"]");

            // Späterer Import mit anderen Texten: Entschiedenes bleibt, Konflikte in der Vorschau
            ObjectNode later = withDescriptions(original, "2026-12-03", "Anderer Text.", "Wieder da.", "Neu verfasst.", "Rewritten.");
            JsonNode second = read(
                mockMvc
                    .perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsBytes(later)))
                    .andExpect(status().isCreated())
            );
            assertThat(second.get("preview").get("conflicts").asInt()).isEqualTo(3);
            assertThat(second.get("samples").get("conflicts").findValuesAsString("slug")).containsExactlyInAnyOrder("ex-3-4-sit-up", "ex-90-90-hamstring", "ex-3d-lunge-warmup");
            // Nur der ungeprüfte deutsche Text der Übung mit bearbeitetem englischen Text ändert sich
            assertThat(second.get("preview").get("descriptions").asInt()).isEqualTo(1);
            mockMvc.perform(post(BASE + "/imports/{id}/execute", second.get("id").asString()).with(admin(admin)).with(csrf())).andExpect(status().isOk());
            assertThat(jdbc.queryForObject("select description_de from exercise where id = ?", String.class, translated)).isEqualTo("Leg dich auf den Rücken.");
            assertThat(jdbc.queryForObject("select description_de from exercise where id = ?", String.class, discarded)).isNull();
            assertThat(jdbc.queryForObject("select description_en from exercise where id = ?", String.class, generated)).isEqualTo("Step forward into a lunge.");
            assertThat(jdbc.queryForObject("select description_de from exercise where id = ?", String.class, generated)).isEqualTo("Neu verfasst.");
        } finally {
            usage.setCount(generated, 0);
            usage.setCount(translated, 0);
            jdbc.update(
                "update exercise set description_de_reviewed_at = null, description_en_reviewed_at = null where slug in (?, ?, ?, ?)",
                slugs.toArray()
            );
            JsonNode restore = read(
                mockMvc.perform(post(BASE + "/imports").with(admin(admin)).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(original))
            );
            mockMvc.perform(post(BASE + "/imports/{id}/execute", restore.get("id").asString()).with(admin(admin)).with(csrf())).andExpect(status().isOk());
            assertThat(library.version().dataVersion()).isEqualTo("2026-11-13");
            assertThat(automaticDescriptions()).isEqualTo(automaticBefore);
        }
    }

    private long automaticDescriptions() {
        return jdbc.queryForObject(
            "select count(*) from exercise where description_de_origin in ('translated', 'generated', 'edited') or description_en_origin in ('translated', 'generated', 'edited')",
            Long.class
        );
    }

    /** Übungsdatei mit Texten des Stapellaufs für vier Übungen (#104). */
    private ObjectNode withDescriptions(byte[] original, String version, String sitUpDe, String hamstringDe, String lungeDe, String lungeEn) {
        ObjectNode file = (ObjectNode) json.readTree(original);
        file.put("version", version);
        for (JsonNode node : file.get("exercises")) {
            ObjectNode exercise = (ObjectNode) node;
            switch (exercise.get("id").asString()) {
                case "ex-3-4-sit-up" -> exercise.put("descriptionDe", sitUpDe).put("descriptionDeSource", "uebersetzt");
                case "ex-90-90-hamstring" -> exercise.put("descriptionDe", hamstringDe).put("descriptionDeSource", "uebersetzt");
                case "ex-3d-lunge-warmup" -> exercise
                    .put("descriptionDe", lungeDe)
                    .put("descriptionDeSource", "generiert")
                    .put("descriptionEn", lungeEn)
                    .put("descriptionEnSource", "generiert");
                // Der Grundbestand hat inzwischen für jede Übung einen Text (#327): hier ohne Texte, damit die Lücke gilt
                case "ex-abduction-while-standing" -> exercise
                    .put("descriptionGap", "unsicher")
                    .remove(List.of("descriptionDe", "descriptionDeSource", "descriptionDeDate", "descriptionEn", "descriptionEnSource", "descriptionEnDate"));
                default -> {}
            }
        }
        return file;
    }

    private String version(TestUser admin, UUID id) throws Exception {
        return json.writeValueAsString(Map.of("version", adminVersion(admin, id)));
    }

    private static JsonNode item(JsonNode list, UUID id) {
        for (JsonNode item : list.get("items")) {
            if (item.get("exercise").get("id").asString().equals(id.toString())) {
                return item;
            }
        }
        return null;
    }

    // --- Hilfen ---

    private static RequestPostProcessor admin(TestUser user) {
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    private ResultActions merge(TestUser admin, UUID id, UUID target) throws Exception {
        long version = adminVersionOrZero(admin, id);
        return mockMvc.perform(
            post(BASE + "/{id}/merge", id)
                .with(admin(admin))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of("version", version, "targetId", target)))
        );
    }

    private long adminVersion(TestUser admin, UUID id) throws Exception {
        return read(mockMvc.perform(get(BASE + "/{id}", id).with(admin(admin))).andExpect(status().isOk())).get("version").asLong();
    }

    private long adminVersionOrZero(TestUser admin, UUID id) throws Exception {
        JsonNode node = read(mockMvc.perform(get(BASE + "/{id}", id).with(admin(admin))));
        return node.has("version") ? node.get("version").asLong() : 0;
    }

    private UUID createOwn(TestUser user, String name) throws Exception {
        UUID id = UUID.randomUUID();
        JsonNode created = pushOne(user, op(id, "CREATE", fields(name, name), Instant.now().minusSeconds(60)));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        return id;
    }

    /** Eigene Übung anlegen und für alle vorschlagen. */
    private UUID propose(TestUser user, String name) throws Exception {
        UUID id = createOwn(user, name);
        mockMvc
            .perform(post("/api/exercises/{id}/proposal", id).with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"ignoreSimilar\":true}"))
            .andExpect(status().isOk());
        return id;
    }

    // --- Pläne (#58) ---

    /** Legt einen Plan über die Synchronisation an: je Planübung (UUID) die Übung; liefert die Version. */
    private long pushPlan(TestUser user, UUID planId, Map<UUID, UUID> exercises) throws Exception {
        List<Map<String, Object>> list = new java.util.ArrayList<>();
        exercises.forEach((id, exerciseId) ->
            list.add(Map.of("id", id, "exerciseId", exerciseId, "sets", List.of(Map.of("reps", 10, "restSeconds", 90))))
        );
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("name", "Plan " + planId);
        patch.put("tags", List.of("pull"));
        patch.put("exercises", list);
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "plan");
        op.put("id", planId);
        op.put("baseVersion", null);
        op.put("op", "CREATE");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        JsonNode result = read(
            mockMvc
                .perform(
                    post("/api/sync/push")
                        .with(user.login())
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json.writeValueAsString(Map.of("operations", List.of(op))))
                )
                .andExpect(status().isOk())
        ).get("results").get(0);
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return result.get("version").asLong();
    }

    private UUID planExercise(UUID planExerciseId) {
        return jdbc.queryForObject("select exercise_id from plan_exercise where id = ?", UUID.class, planExerciseId);
    }

    private long planVersion(UUID planId) {
        return jdbc.queryForObject("select version from workout_plan where id = ?", Long.class, planId);
    }

    private JsonNode lastPlanChange(TestUser user, UUID planId) throws Exception {
        JsonNode changes = read(mockMvc.perform(get("/api/sync/changes").param("since", "0").with(user.login())).andExpect(status().isOk()));
        JsonNode last = null;
        for (JsonNode change : changes.get("changes")) {
            if (change.get("entity").asString().equals("plan") && change.get("id").asString().equals(planId.toString())) {
                last = change;
            }
        }
        assertThat(last).as("Änderung des Plans in der Änderungsfolge").isNotNull();
        return last;
    }

    private JsonNode read(ResultActions result) throws Exception {
        return json.readTree(result.andReturn().getResponse().getContentAsString());
    }

    private static Map<String, Object> fields(String nameDe, String nameEn) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("nameDe", nameDe);
        fields.put("nameEn", nameEn);
        fields.put("category", "pull");
        fields.put("movementPattern", "horizontal_pull");
        fields.put("equipment", "cable");
        fields.put("muscleGroups", List.of("upper_back", "rear_delts"));
        fields.put("defaultTrackingType", "reps_weight");
        fields.put("trackingTypes", List.of("reps_weight"));
        fields.put("unilateral", false);
        return fields;
    }

    private static Map<String, Object> op(UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", ExerciseSyncHandler.ENTITY);
        op.put("id", id);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", clientTs);
        return op;
    }

    private JsonNode pushOne(TestUser user, Map<String, Object> operation) throws Exception {
        String body = mockMvc
            .perform(
                post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(operation))))
            )
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }
}

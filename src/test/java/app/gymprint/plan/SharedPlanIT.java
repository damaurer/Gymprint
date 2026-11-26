package app.gymprint.plan;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.plan.domain.WorkoutPlan;
import app.gymprint.plan.repository.WorkoutPlanRepository;
import app.gymprint.plan.service.PlanSyncHandler;
import app.gymprint.plan.service.SharedPlanSyncHandler;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #62 auf dem Server: Plan per Link teilen, Vorschau, Übernahme, Widerruf, Ablauf. */
class SharedPlanIT extends AbstractRepositoryIT {

    private static final UUID BENCH = Exercise.libraryId("ex-bench-press");
    private static final SecureRandom RANDOM = new SecureRandom();

    @Autowired
    private JsonMapper json;

    @Autowired
    private WorkoutPlanRepository plans;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void sharedPlanWithOwnExerciseIsCopiedIndependently() throws Exception {
        TestUser sportler1 = newUser();
        TestUser sportler2 = newUser();
        UUID own = ownExercise(sportler1, "Kabelzug einarmig " + UUID.randomUUID());
        UUID planId = UUID.randomUUID();
        UUID group = UUID.randomUUID();
        Map<String, Object> first = exercise(UUID.randomUUID(), own, 3);
        first.put("groupId", group);
        first.put("groupType", "superset");
        first.put("groupParams", Map.of("rounds", 3));
        Map<String, Object> second = exercise(UUID.randomUUID(), BENCH, 2);
        second.put("groupId", group);
        second.put("groupType", "superset");
        second.put("groupParams", Map.of("rounds", 3));
        JsonNode created = push(sportler1, op(PlanSyncHandler.ENTITY, planId, "CREATE", Map.of("name", "Oberkörper", "description", "Mein Plan", "tags", List.of("push"), "exercises", List.of(first, second))));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");

        // Link offline erzeugt: vor dem Abgleich kennt ihn der Server nicht
        String token = token();
        expectUnavailable(preview(sportler2, token));
        UUID shareId = UUID.randomUUID();
        JsonNode share = push(sportler1, op(SharedPlanSyncHandler.ENTITY, shareId, "CREATE", sharePatch(planId, token, "Von deinem Trainingspartner", null)));
        assertThat(share.get("status").asString()).as(share.toString()).isEqualTo("APPLIED");
        assertThat(share.get("server").has("tokenHash")).isFalse();
        assertThat(share.get("server").get("revoked").asBoolean()).isFalse();

        // Vorschau ohne Angabe, wer geteilt hat; der Hinweis kommt von der Person selbst
        String previewBody = preview(sportler2, token).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode previewed = json.readTree(previewBody);
        assertThat(previewed.get("name").asString()).isEqualTo("Oberkörper");
        assertThat(previewed.get("note").asString()).isEqualTo("Von deinem Trainingspartner");
        assertThat(previewed.get("exercises")).hasSize(2);
        assertThat(previewed.get("exercises").get(0).get("own").asBoolean()).isTrue();
        assertThat(previewed.get("exercises").get(0).get("nameDe").asString()).startsWith("Kabelzug einarmig");
        assertThat(previewed.get("exercises").get(0).get("sets")).hasSize(3);
        assertThat(previewed.get("exercises").get(1).get("nameDe").asString()).isNotBlank();
        assertThat(previewBody)
            .doesNotContain(sportler1.ownerId().toString())
            .doesNotContain(sportler1.subject())
            .doesNotContain(own.toString())
            .doesNotContain(planId.toString())
            .doesNotContain("Test Person");

        // Änderung am Original nach dem Teilen gehört nicht zur Momentaufnahme
        long version = created.get("version").asLong();
        push(sportler1, op(PlanSyncHandler.ENTITY, planId, "UPDATE", version, Map.of("name", "Oberkörper neu")));

        UUID copyId = UUID.randomUUID();
        JsonNode accepted = json.readTree(accept(sportler2, token, copyId).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertThat(accepted.get("planId").asString()).isEqualTo(copyId.toString());
        // Verlorene Antwort: dieselbe Übernahme noch einmal legt nichts doppelt an
        accept(sportler2, token, copyId).andExpect(status().isOk());

        WorkoutPlan copy = tx.execute(status -> {
            WorkoutPlan plan = plans.findByIdAndOwnerId(copyId, sportler2.ownerId()).orElseThrow();
            plan.getExercises().forEach(exercise -> exercise.getSets().size());
            return plan;
        });
        assertThat(copy.getName()).isEqualTo("Oberkörper");
        assertThat(copy.getOrigin().wire()).isEqualTo("shared");
        assertThat(copy.getExercises()).hasSize(2);
        UUID copiedExercise = copy.getExercises().getFirst().getExerciseId();
        assertThat(copiedExercise).isNotEqualTo(own);
        assertThat(copy.getExercises().get(1).getExerciseId()).isEqualTo(BENCH);
        assertThat(copy.getExercises().getFirst().getGroupId()).isNotEqualTo(group).isEqualTo(copy.getExercises().get(1).getGroupId());
        assertThat(jdbc.queryForObject("select owner_id from exercise where id = ?", UUID.class, copiedExercise)).isEqualTo(sportler2.ownerId());
        assertThat(jdbc.queryForObject("select visibility from exercise where id = ?", String.class, copiedExercise)).isEqualTo("private");

        // Beide Kopien erreichen die Geräte von sportler2 über die Änderungsfolge
        JsonNode changes = json.readTree(
            mockMvc.perform(get("/api/sync/changes").param("since", "0").with(sportler2.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
        List<String> entities = changes.get("changes").valueStream().map(change -> change.get("entity").asString() + "/" + change.get("id").asString()).toList();
        assertThat(entities).contains("plan/" + copyId, "exercise/" + copiedExercise);

        // Spätere Änderungen am Original wirken nicht auf die Kopie (FR-10)
        push(sportler1, op("exercise", own, "UPDATE", Map.of("nameDe", "Umbenannt")));
        assertThat(jdbc.queryForObject("select name from workout_plan where id = ?", String.class, copyId)).isEqualTo("Oberkörper");
        assertThat(jdbc.queryForObject("select name_de from exercise where id = ?", String.class, copiedExercise)).startsWith("Kabelzug einarmig");

        // Ein zweiter Plan mit derselben Übung verwendet die schon übernommene Übung wieder
        UUID secondCopy = UUID.randomUUID();
        accept(sportler2, token, secondCopy).andExpect(status().isOk());
        UUID reused = tx.execute(status -> plans.findByIdAndOwnerId(secondCopy, sportler2.ownerId()).orElseThrow().getExercises().getFirst().getExerciseId());
        assertThat(reused).isEqualTo(copiedExercise);

        // Datenauskunft der teilenden Person enthält den Link ohne Prüfsumme
        String exported = mockMvc.perform(get("/api/account/export").with(sportler1.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        assertThat(exported).contains("sharedPlans").contains(shareId.toString()).doesNotContain(hash(token));
    }

    @Test
    void revokedExpiredAndUnknownLinksLookTheSame() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        UUID planId = UUID.randomUUID();
        push(owner, op(PlanSyncHandler.ENTITY, planId, "CREATE", Map.of("name", "Beine", "exercises", List.of(exercise(UUID.randomUUID(), BENCH, 1)))));

        String revokedToken = token();
        UUID revokedId = UUID.randomUUID();
        push(owner, op(SharedPlanSyncHandler.ENTITY, revokedId, "CREATE", sharePatch(planId, revokedToken, null, null)));
        preview(other, revokedToken).andExpect(status().isOk());
        JsonNode revoked = push(owner, op(SharedPlanSyncHandler.ENTITY, revokedId, "UPDATE", Map.of("revoked", true)));
        assertThat(revoked.get("server").get("revoked").asBoolean()).isTrue();
        // Ein älterer Stand macht den Widerruf nicht rückgängig
        assertThat(push(owner, op(SharedPlanSyncHandler.ENTITY, revokedId, "UPDATE", Map.of("revoked", false))).get("server").get("revoked").asBoolean()).isTrue();

        String expiredToken = token();
        push(owner, op(SharedPlanSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", sharePatch(planId, expiredToken, null, Instant.now().minus(Duration.ofMinutes(1)))));

        String body = expectUnavailable(preview(other, revokedToken));
        assertThat(expectUnavailable(preview(other, expiredToken))).isEqualTo(body);
        assertThat(expectUnavailable(preview(other, token()))).isEqualTo(body);
        assertThat(expectUnavailable(preview(other, "kurz"))).isEqualTo(body);
        expectUnavailable(accept(other, revokedToken, UUID.randomUUID()));

        // Gültiger Link mit Ablauf in der Zukunft
        String later = token();
        push(owner, op(SharedPlanSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", sharePatch(planId, later, null, Instant.now().plus(Duration.ofDays(7)))));
        preview(other, later).andExpect(status().isOk());

        // Ohne Anmeldung keine Vorschau (E-06)
        mockMvc
            .perform(post("/api/shared-plans/preview").with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("token", later))))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void linksAreOwnedImmutableAndDeletedWithTheirPlan() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        UUID planId = UUID.randomUUID();
        push(owner, op(PlanSyncHandler.ENTITY, planId, "CREATE", Map.of("name", "Zug", "exercises", List.of(exercise(UUID.randomUUID(), BENCH, 1)))));

        // Fremder Plan sieht aus wie ein unbekannter
        JsonNode foreign = push(other, op(SharedPlanSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", sharePatch(planId, token(), null, null)));
        assertThat(foreign.get("errorKey").asString()).isEqualTo("error.notFound");

        String token = token();
        UUID shareId = UUID.randomUUID();
        push(owner, op(SharedPlanSyncHandler.ENTITY, shareId, "CREATE", sharePatch(planId, token, "Hinweis", null)));
        // Dieselbe Prüfsumme ein zweites Mal ist ungültig
        assertThat(push(owner, op(SharedPlanSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", sharePatch(planId, token, null, null))).get("status").asString()).isEqualTo("REJECTED");
        // Nach dem Anlegen ändert sich nur der Widerruf
        assertThat(push(owner, op(SharedPlanSyncHandler.ENTITY, shareId, "UPDATE", Map.of("note", "anders"))).get("status").asString()).isEqualTo("REJECTED");
        assertThat(push(owner, op(SharedPlanSyncHandler.ENTITY, shareId, "UPDATE", Map.of("note", "Hinweis"))).get("status").asString()).isEqualTo("APPLIED");
        assertThat(push(other, op(SharedPlanSyncHandler.ENTITY, shareId, "UPDATE", Map.of("revoked", true))).get("errorKey").asString()).isEqualTo("error.notFound");
        // Ungültige Werte
        for (Map<String, Object> patch : List.of(
            Map.<String, Object>of("planId", planId.toString(), "tokenHash", "ABC"),
            Map.<String, Object>of("planId", planId.toString(), "tokenHash", hash(token()), "note", "x".repeat(201)),
            Map.<String, Object>of("planId", planId.toString(), "tokenHash", hash(token()), "expiresAt", Instant.now().plus(Duration.ofDays(400)).toString()),
            Map.<String, Object>of("tokenHash", hash(token()))
        )) {
            assertThat(push(owner, op(SharedPlanSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", patch)).get("status").asString()).as(patch.toString()).isEqualTo("REJECTED");
        }

        // Mit dem Plan verschwinden seine Links, auch in der Änderungsfolge
        push(owner, op(PlanSyncHandler.ENTITY, planId, "DELETE", null));
        assertThat(jdbc.queryForObject("select count(*) from shared_plan where id = ?", Long.class, shareId)).isZero();
        expectUnavailable(preview(other, token));
        JsonNode changes = json.readTree(
            mockMvc.perform(get("/api/sync/changes").param("since", "0").with(owner.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString()
        );
        assertThat(
            changes.get("changes").valueStream().anyMatch(change -> change.get("id").asString().equals(shareId.toString()) && change.get("kind").asString().equals("DELETED"))
        ).isTrue();
    }

    private String expectUnavailable(ResultActions result) throws Exception {
        String body = result.andExpect(status().isNotFound()).andReturn().getResponse().getContentAsString();
        JsonNode problem = json.readTree(body);
        assertThat(problem.get("errorKey").asString()).isEqualTo("error.share.unavailable");
        // Korrelations-ID unterscheidet sich je Anfrage; der Rest ist gleich
        return problem.get("type").asString() + problem.get("errorKey").asString() + problem.get("status").asString();
    }

    private ResultActions preview(TestUser user, String token) throws Exception {
        return mockMvc.perform(
            post("/api/shared-plans/preview").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("token", token)))
        );
    }

    private ResultActions accept(TestUser user, String token, UUID planId) throws Exception {
        return mockMvc.perform(
            post("/api/shared-plans/accept")
                .with(user.login())
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of("token", token, "planId", planId)))
        );
    }

    private static String token() {
        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    private static String hash(String token) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8)));
    }

    private static Map<String, Object> sharePatch(UUID planId, String token, String note, Instant expiresAt) throws Exception {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("planId", planId.toString());
        patch.put("tokenHash", hash(token));
        patch.put("note", note);
        patch.put("expiresAt", expiresAt == null ? null : expiresAt.toString());
        patch.put("revoked", false);
        return patch;
    }

    private static Map<String, Object> exercise(UUID id, UUID exerciseId, int sets) {
        Map<String, Object> exercise = new LinkedHashMap<>();
        exercise.put("id", id);
        exercise.put("exerciseId", exerciseId);
        exercise.put("sets", java.util.Collections.nCopies(sets, Map.of("reps", 10, "weightKg", 20, "restSeconds", 60)));
        return exercise;
    }

    private UUID ownExercise(TestUser user, String name) throws Exception {
        UUID id = UUID.randomUUID();
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("nameDe", name);
        fields.put("nameEn", "Single arm cable");
        fields.put("category", "pull");
        fields.put("movementPattern", "horizontal_pull");
        fields.put("equipment", "cable");
        fields.put("muscleGroups", List.of("upper_back"));
        fields.put("defaultTrackingType", "reps_weight");
        fields.put("trackingTypes", List.of("reps_weight"));
        fields.put("unilateral", false);
        JsonNode result = push(user, op("exercise", id, "CREATE", fields));
        assertThat(result.get("status").asString()).as(result.toString()).isEqualTo("APPLIED");
        return id;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        String body = mockMvc
            .perform(
                post("/api/sync/push")
                    .with(user.login())
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json.writeValueAsString(Map.of("operations", List.of(operation))))
            )
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch) {
        return op(entity, id, type, null, patch);
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Long baseVersion, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("baseVersion", baseVersion);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        return op;
    }
}

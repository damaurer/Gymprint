package app.gymprint.profile;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.ai.domain.ChatMessage;
import app.gymprint.ai.domain.ChatRole;
import app.gymprint.ai.domain.Conversation;
import app.gymprint.ai.domain.ToolInvocation;
import app.gymprint.ai.repository.ChatMessageRepository;
import app.gymprint.ai.repository.ConversationRepository;
import app.gymprint.ai.repository.ToolInvocationRepository;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.profile.domain.HealthDataConsent;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.domain.ProvenanceOrigin;
import app.gymprint.profile.domain.TextVariant;
import app.gymprint.profile.repository.BodyMeasurementRepository;
import app.gymprint.profile.repository.FitnessProfileRepository;
import app.gymprint.profile.repository.HealthDataConsentRepository;
import app.gymprint.profile.repository.LimitationRepository;
import app.gymprint.profile.repository.SettingProvenanceRepository;
import app.gymprint.profile.service.HealthConsentService;
import app.gymprint.profile.service.ProfileIds;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.sync.service.SyncFeedService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #105 auf dem Server: Profil, Einwilligung, Widerruf, Herkunft, Textfassung, Datenvertrag. */
class ProfileIT extends AbstractRepositoryIT {

    @Autowired
    private JsonMapper json;

    @Autowired
    private ProfileService profileService;

    @Autowired
    private HealthConsentService consentService;

    @Autowired
    private FitnessProfileRepository profiles;

    @Autowired
    private BodyMeasurementRepository measurements;

    @Autowired
    private LimitationRepository limitations;

    @Autowired
    private HealthDataConsentRepository consents;

    @Autowired
    private SettingProvenanceRepository provenances;

    @Autowired
    private SyncFeedService feed;

    @Autowired
    private UserDataRegistry registry;

    @Autowired
    private ExerciseLibraryService library;

    @Autowired
    private ConversationRepository conversations;

    @Autowired
    private ChatMessageRepository messages;

    @Autowired
    private ToolInvocationRepository invocations;

    @Test
    void everySectionCanBeFilledChangedAndClearedLatestWins() throws Exception {
        TestUser user = newUser();
        Instant t0 = Instant.now().minusSeconds(600);
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("mainGoal", "strength");
        fields.put("secondaryGoal", "mobility");
        fields.put("experience", "beginner");
        fields.put("daysPerWeek", 4);
        fields.put("sessionMinutes", 45);
        fields.put("sex", "male");
        JsonNode created = push(user, op("fitness-profile", user.ownerId(), "CREATE", fields, t0));
        assertThat(created.get("status").asString()).as(created.toString()).isEqualTo("APPLIED");
        assertThat(created.get("server").get("trainingYears").isNull()).isTrue();

        // Zwei Geräte: das neuere Feld gewinnt; Leeren ist eine Änderung wie jede andere
        Map<String, Object> cleared = new LinkedHashMap<>();
        cleared.put("secondaryGoal", null);
        cleared.put("daysPerWeek", 5);
        push(user, op("fitness-profile", user.ownerId(), "UPDATE", cleared, t0.plusSeconds(60)));
        JsonNode older = push(user, op("fitness-profile", user.ownerId(), "UPDATE", Map.of("daysPerWeek", 2), t0.plusSeconds(30)));
        assertThat(older.get("discardedFields")).extracting(JsonNode::asString).containsExactly("daysPerWeek");
        assertThat(older.get("server").get("secondaryGoal").isNull()).isTrue();
        assertThat(older.get("server").get("daysPerWeek").asInt()).isEqualTo(5);

        // Ungültige Werte, fremde und falsche IDs
        assertThat(errorKey(push(user, op("fitness-profile", user.ownerId(), "UPDATE", Map.of("mainGoal", "flying"), Instant.now())))).isEqualTo("error.validation");
        assertThat(errorKey(push(user, op("fitness-profile", user.ownerId(), "UPDATE", Map.of("knownMaxes", Map.of("ex-curl", 40)), Instant.now())))).isEqualTo("error.validation");
        assertThat(errorKey(push(user, op("fitness-profile", UUID.randomUUID(), "CREATE", fields, Instant.now())))).isEqualTo("error.notFound");
        TestUser other = newUser();
        assertThat(errorKey(push(other, op("fitness-profile", user.ownerId(), "UPDATE", Map.of("experience", "expert"), Instant.now())))).isEqualTo("error.notFound");
        assertThat(errorKey(push(other, op("limitation", user.ownerId(), "UPDATE", field("note", null), Instant.now())))).isEqualTo("error.notFound");

        // Notizen: anlegen, deaktivieren, löschen
        UUID note = UUID.randomUUID();
        assertThat(push(user, op("training-note", note, "CREATE", Map.of("text", "  Hindernislauf im Mai "), Instant.now())).get("server").get("text").asString()).isEqualTo("Hindernislauf im Mai");
        assertThat(push(user, op("training-note", note, "UPDATE", Map.of("active", false), Instant.now())).get("server").get("active").asBoolean()).isFalse();
        assertThat(errorKey(push(other, op("training-note", note, "DELETE", null, Instant.now())))).isEqualTo("error.notFound");
        assertThat(push(user, op("training-note", note, "DELETE", null, Instant.now())).get("status").asString()).isEqualTo("APPLIED");

        // Vorlieben: ID aus Person und Übung
        UUID bench = library.listedBySlug("ex-bench-press").orElseThrow().id();
        UUID preference = ProfileIds.exercisePreference(user.ownerId(), bench);
        assertThat(push(user, op("exercise-preference", preference, "CREATE", Map.of("exerciseId", bench.toString(), "kind", "favorite"), Instant.now())).get("status").asString()).isEqualTo("APPLIED");
        assertThat(errorKey(push(user, op("exercise-preference", UUID.randomUUID(), "CREATE", Map.of("exerciseId", bench.toString(), "kind", "favorite"), Instant.now())))).isEqualTo("error.notFound");
        push(user, op("exercise-preference", preference, "UPDATE", Map.of("kind", "excluded"), Instant.now()));
        assertThat(profileService.excludedExercises(user.ownerId())).containsExactly(bench);
        assertThat(profileService.excludedExercises(other.ownerId())).isEmpty();

        // Andere Geräte erfahren alles über die Änderungsfolge
        assertThat(feed.changes(user.ownerId(), 0, null).changes()).extracting(SyncFeedService.ChangeDto::entity).contains("fitness-profile", "training-note", "exercise-preference");
        assertThat(profileService.textVariant(user.ownerId())).isEqualTo(TextVariant.MALE);
        assertThat(profileService.textVariant(other.ownerId())).isEqualTo(TextVariant.NEUTRAL);
    }

    @Test
    void healthDataNeedsTheConsentWhichIsOnlyGrantedOnlineInTheCurrentVersion() throws Exception {
        TestUser user = newUser();
        LocalDate date = LocalDate.of(2026, 11, 20);
        UUID measurement = ProfileIds.bodyMeasurement(user.ownerId(), date);
        Map<String, Object> weight = Map.of("date", date.toString(), "weightKg", 80.25);
        assertThat(errorKey(push(user, op("body-measurement", measurement, "CREATE", weight, Instant.now())))).isEqualTo("error.profile.healthConsentRequired");
        assertThat(errorKey(push(user, op("limitation", user.ownerId(), "CREATE", Map.of("bodyAreas", List.of("knee_left")), Instant.now())))).isEqualTo("error.profile.healthConsentRequired");
        assertThat(errorKey(push(user, op("fitness-profile", user.ownerId(), "CREATE", Map.of("heightCm", 180), Instant.now())))).isEqualTo("error.profile.healthConsentRequired");
        // Leeren geht immer
        assertThat(push(user, op("fitness-profile", user.ownerId(), "CREATE", field("heightCm", null), Instant.now())).get("status").asString()).isEqualTo("APPLIED");
        // Erteilen nur über REST, nicht über die Warteschlange
        assertThat(push(user, op("health-data-consent", UUID.randomUUID(), "CREATE", Map.of("revoked", true), Instant.now())).get("status").asString()).isEqualTo("REJECTED");

        mockMvc
            .perform(post("/api/profile/health-consent").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":0}"))
            .andExpect(status().isBadRequest());
        mockMvc
            .perform(post("/api/profile/health-consent").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + (HealthDataConsent.CURRENT_VERSION + 1) + "}"))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.profile.healthConsentOutdated"));
        mockMvc
            .perform(post("/api/profile/health-consent").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content("{\"version\":" + HealthDataConsent.CURRENT_VERSION + "}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.active").value(true));
        assertThat(profileService.healthConsent(user.ownerId())).isTrue();

        JsonNode saved = push(user, op("body-measurement", measurement, "CREATE", weight, Instant.now()));
        assertThat(saved.get("server").get("weightKg").asDouble()).isEqualTo(80.3);
        assertThat(errorKey(push(user, op("body-measurement", ProfileIds.bodyMeasurement(user.ownerId(), date.plusDays(1)), "CREATE", weight, Instant.now())))).isEqualTo("error.notFound");
        JsonNode limitation = push(user, op("limitation", user.ownerId(), "CREATE", Map.of("bodyAreas", List.of("knee_left", "neck", "neck"), "note", "Keine tiefen Sprünge"), Instant.now()));
        assertThat(limitation.get("server").get("bodyAreas")).extracting(JsonNode::asString).containsExactly("neck", "knee_left");
        assertThat(limitation.get("server").get("activeSince").isNull()).isFalse();

        // Eine andere Person erhält 404, auch beim Widerruf
        TestUser other = newUser();
        UUID consentId = consents.findFirstByOwnerIdOrderByGrantedAtDescIdDesc(user.ownerId()).orElseThrow().getId();
        assertThat(errorKey(push(other, op("health-data-consent", consentId, "UPDATE", Map.of("revoked", true), Instant.now())))).isEqualTo("error.notFound");
        assertThat(errorKey(push(other, op("body-measurement", measurement, "DELETE", null, Instant.now())))).isEqualTo("error.notFound");
    }

    @Test
    void revokingWorksOfflineRedactsSnapshotsAndDeletesOnRequest() throws Exception {
        TestUser user = newUser();
        consentService.grant(user.ownerId(), HealthDataConsent.CURRENT_VERSION);
        LocalDate date = LocalDate.of(2026, 11, 21);
        push(user, op("body-measurement", ProfileIds.bodyMeasurement(user.ownerId(), date), "CREATE", Map.of("date", date.toString(), "weightKg", 80), Instant.now()));
        push(user, op("limitation", user.ownerId(), "CREATE", Map.of("bodyAreas", List.of("lower_back")), Instant.now()));
        push(user, op("fitness-profile", user.ownerId(), "CREATE", Map.of("birthYear", 1990, "heightCm", 175, "mainGoal", "strength"), Instant.now()));
        Instant spoken = Instant.now().minusSeconds(3600);
        profileService.recordProvenance(user.ownerId(), ProfileSection.LIMITATIONS, ProvenanceOrigin.CONVERSATION, spoken, "Mein Rücken zwickt", null);
        profileService.recordProvenance(user.ownerId(), ProfileSection.GOAL, ProvenanceOrigin.CONVERSATION, spoken, "Ich will stärker werden", null);

        // Momentaufnahme eines früheren Werkzeugergebnisses mit Gesundheitsangaben
        UUID invocation = tx.execute(status -> {
            Conversation conversation = conversations.saveAndFlush(new Conversation(UUID.randomUUID(), user.ownerId(), Instant.now()));
            ChatMessage message = messages.saveAndFlush(new ChatMessage(UUID.randomUUID(), user.ownerId(), conversation.getId(), ChatRole.ASSISTANT, Instant.now()));
            ToolInvocation stored = new ToolInvocation(UUID.randomUUID(), user.ownerId(), message.getId(), "get_fitness_profile");
            stored.record("{}", "{\"goal\":{\"main\":\"strength\"},\"health\":{\"restrictions\":[\"unterer Rücken eingeschränkt\"]}}", true, 5);
            return invocations.saveAndFlush(stored).getId();
        });

        // Widerruf über die Warteschlange (offline möglich), zunächst ohne Löschen
        UUID consentId = consents.findFirstByOwnerIdOrderByGrantedAtDescIdDesc(user.ownerId()).orElseThrow().getId();
        JsonNode revoked = push(user, op("health-data-consent", consentId, "UPDATE", Map.of("revoked", true), Instant.now().minusSeconds(5)));
        assertThat(revoked.get("server").get("revokedAt").isNull()).isFalse();
        assertThat(profileService.healthConsent(user.ownerId())).isFalse();
        assertThat(profileService.coachProfile(user.ownerId()).health()).isEmpty();
        assertThat(provenances.findByOwnerIdAndSection(user.ownerId(), "limitations").orElseThrow().getQuote()).isNull();
        assertThat(provenances.findByOwnerIdAndSection(user.ownerId(), "goal").orElseThrow().getQuote()).isEqualTo("Ich will stärker werden");
        String redacted = invocations.findByIdAndOwnerId(invocation, user.ownerId()).orElseThrow().getResult();
        assertThat(redacted).doesNotContain("Rücken").contains("\"healthRedacted\":true", "strength");
        assertThat(measurements.countByOwnerId(user.ownerId())).isEqualTo(1);
        assertThat(errorKey(push(user, op("limitation", user.ownerId(), "UPDATE", Map.of("bodyAreas", List.of("hip")), Instant.now())))).isEqualTo("error.profile.healthConsentRequired");

        // Erneut erteilen, dann widerrufen mit „Gesundheitsangaben auch löschen“
        consentService.grant(user.ownerId(), HealthDataConsent.CURRENT_VERSION);
        UUID second = consents.findFirstByOwnerIdOrderByGrantedAtDescIdDesc(user.ownerId()).orElseThrow().getId();
        assertThat(second).isNotEqualTo(consentId);
        push(user, op("health-data-consent", second, "UPDATE", Map.of("revoked", true, "purge", true), Instant.now()));
        assertThat(measurements.countByOwnerId(user.ownerId())).isZero();
        assertThat(limitations.countByOwnerId(user.ownerId())).isZero();
        assertThat(profiles.findByIdAndOwnerId(user.ownerId(), user.ownerId())).hasValueSatisfying(profile -> {
            assertThat(profile.getBirthYear()).isNull();
            assertThat(profile.getHeightCm()).isNull();
            assertThat(profile.getMainGoal()).isEqualTo("strength");
        });
        assertThat(provenances.findByOwnerIdAndSection(user.ownerId(), "limitations")).isEmpty();
        assertThat(consents.findAllByOwnerIdOrderByGrantedAtAscIdAsc(user.ownerId())).hasSize(2).allSatisfy(consent -> assertThat(consent.getRevokedAt()).isNotNull());
    }

    @Test
    void provenanceShowsTheConversationUntilThePersonEditsTheSection() throws Exception {
        TestUser user = newUser();
        Instant spoken = Instant.parse("2026-11-12T18:00:00Z");
        profileService.recordProvenance(user.ownerId(), ProfileSection.AVAILABILITY, ProvenanceOrigin.CONVERSATION, spoken, "Drei Mal die Woche, je eine Stunde", null);
        // Ohne Einwilligung kein Zitat zu Gesundheitsangaben
        profileService.recordProvenance(user.ownerId(), ProfileSection.LIMITATIONS, ProvenanceOrigin.CONVERSATION, spoken, "Mein linkes Knie zwickt", null);
        assertThat(provenances.findByOwnerIdAndSection(user.ownerId(), "limitations").orElseThrow().getQuote()).isNull();
        assertThat(provenances.findByOwnerIdAndSection(user.ownerId(), "availability").orElseThrow().getRecordedAt()).isEqualTo(spoken);

        // Ziel ändern lässt die Verfügbarkeit unberührt; ein älterer, verworfener Wert auch
        push(user, op("fitness-profile", user.ownerId(), "CREATE", Map.of("mainGoal", "endurance", "daysPerWeek", 3), Instant.now()));
        assertThat(provenances.findByOwnerIdAndSection(user.ownerId(), "availability")).isEmpty();
        profileService.recordProvenance(user.ownerId(), ProfileSection.AVAILABILITY, ProvenanceOrigin.CONVERSATION, spoken, "Drei Mal die Woche", null);
        push(user, op("fitness-profile", user.ownerId(), "UPDATE", Map.of("daysPerWeek", 2), Instant.now().minusSeconds(3600)));
        push(user, op("fitness-profile", user.ownerId(), "UPDATE", Map.of("mainGoal", "strength"), Instant.now()));
        assertThat(provenances.findByOwnerIdAndSection(user.ownerId(), "availability")).isPresent();
        assertThat(push(user, op("setting-provenance", UUID.randomUUID(), "CREATE", Map.of("section", "goal"), Instant.now())).get("status").asString()).isEqualTo("REJECTED");
    }

    @Test
    void exportImportCountAndDelete() throws Exception {
        TestUser source = newUser();
        consentService.grant(source.ownerId(), HealthDataConsent.CURRENT_VERSION);
        LocalDate date = LocalDate.of(2026, 11, 20);
        push(source, op("fitness-profile", source.ownerId(), "CREATE", Map.of("mainGoal", "hypertrophy", "heightCm", 170, "knownMaxes", Map.of("ex-squat", 100)), Instant.now()));
        push(source, op("body-measurement", ProfileIds.bodyMeasurement(source.ownerId(), date), "CREATE", Map.of("date", date.toString(), "weightKg", 70.5), Instant.now()));
        UUID bench = library.listedBySlug("ex-bench-press").orElseThrow().id();
        push(source, op("exercise-preference", ProfileIds.exercisePreference(source.ownerId(), bench), "CREATE", Map.of("exerciseId", bench.toString(), "kind", "disliked"), Instant.now()));
        push(source, op("training-note", UUID.randomUUID(), "CREATE", Map.of("text", "Hindernislauf"), Instant.now()));

        UserDataDocument export = registry.export(source.ownerId());
        // Ohne Einwilligung übernimmt der Import keine Gesundheitsangaben: Profil ohne Größe, Messung als Konflikt
        TestUser target = newUser();
        assertThat(section(registry.importData(target.ownerId(), export, ImportMode.PREVIEW)).totals()).isEqualTo(new ImportResult("fitnessProfile", 3, 0, 2));
        registry.importData(target.ownerId(), export, ImportMode.APPLY);
        assertThat(profiles.findByIdAndOwnerId(target.ownerId(), target.ownerId()).orElseThrow().getHeightCm()).isNull();
        assertThat(measurements.countByOwnerId(target.ownerId())).isZero();
        assertThat(profileService.coachProfile(target.ownerId()).dislikedExercises()).containsExactly(bench);
        // Erneuter Import ins Ausgangskonto: alles schon da
        assertThat(section(registry.importData(source.ownerId(), export, ImportMode.APPLY)).totals()).isEqualTo(new ImportResult("fitnessProfile", 0, 4, 0));
        assertThat(registry.count(source.ownerId())).containsEntry("fitnessProfile", 5L);
        registry.deleteAll(source.ownerId());
        assertThat(registry.count(source.ownerId())).containsEntry("fitnessProfile", 0L);
    }

    private static ImportResult section(List<ImportResult> results) {
        return results.stream().filter(result -> result.section().equals("fitnessProfile")).findFirst().orElseThrow();
    }

    private static Map<String, Object> field(String name, Object value) {
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put(name, value);
        return patch;
    }

    private static String errorKey(JsonNode result) {
        return result.get("errorKey") == null ? null : result.get("errorKey").asString();
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", type);
        if (patch != null) {
            op.put("patch", patch);
        }
        op.put("clientTs", clientTs);
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        String body = mockMvc
            .perform(post("/api/sync/push").with(user.login()).with(csrf()).contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(Map.of("operations", List.of(operation)))))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }
}

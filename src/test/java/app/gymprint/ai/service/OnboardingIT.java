package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.ai.AiTestSupport;
import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import app.gymprint.ai.repository.AiModelConfigRepository;
import app.gymprint.ai.repository.AiPlatformSettingRepository;
import app.gymprint.profile.domain.HealthDataConsent;
import app.gymprint.profile.service.FitnessProfileSyncHandler;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Regressionstests des Erstgesprächs (#111, docs/02 §3.7.14) mit festen Gesprächsverläufen über die Endpunkte, den Lauf
 * und {@code ReplayChatModel} ({@code ai/replay/0111-onboarding.json}). Das Modell extrahiert nur in zwei Fällen etwas;
 * sonst antwortet es mit {@code {}} und die Erkennung ohne Modell liest die Antwort. Fragen formuliert es leer, dann
 * steht die feste Frage im Verlauf.
 */
class OnboardingIT extends AbstractRepositoryIT {

    private static final String AK16 = "Ich will Muskeln aufbauen, kann dreimal die Woche eine Stunde und habe Probleme mit der linken Schulter";

    @Autowired
    private AiModelConfigRepository configs;

    @Autowired
    private AiPlatformSettingRepository platform;

    @Autowired
    private ProfileService profiles;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private JsonMapper json;

    @Autowired
    private ConversationSyncHandler conversationSync;

    @Autowired
    private FitnessProfileSyncHandler fitnessProfiles;

    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @BeforeEach
    void replayActive() {
        AiTestSupport.reset(tx, configs, platform);
        AiTestSupport.activate(
            tx,
            entityManager,
            configs,
            AiPurpose.CHAT,
            new AiModelConfig.Settings("replay", "fixtures", null, "local", 32_000, new BigDecimal("0.20"), 8, 200, 4, false)
        );
    }

    /**
     * Abnahmekriterium 16 (Serverteil): keine Frage nach Tagen oder Dauer, Einwilligung für die Schulter, Frage nach der
     * Erfahrung, Zusammenfassung; nach der Bestätigung alles mit Herkunft im Profil und der erste Vorschlag läuft.
     */
    @Test
    void acceptanceCriterionSixteen() throws Exception {
        TestUser user = newUser();
        JsonNode started = start(user);
        UUID id = UUID.fromString(started.get("id").asString());
        assertThat(started.get("status").asString()).isEqualTo("running");
        assertThat(started.get("repeated").asBoolean()).isFalse();
        assertThat(lastAssistant(user, started)).contains("Beschwerden");

        JsonNode first = answer(user, id, AK16, null);
        assertThat(first.at("/pending/kind").asString()).isEqualTo("field");
        assertThat(first.at("/pending/field").asString()).isEqualTo("experience");
        assertThat(field(first, "goal").get("value").asString()).isEqualTo("hypertrophy");
        assertThat(field(first, "days_per_week").get("value").asInt()).isEqualTo(3);
        assertThat(field(first, "session_minutes").get("value").asInt()).isEqualTo(60);
        assertThat(field(first, "session_minutes").get("quote").asString()).isEqualTo("eine Stunde");
        // ohne Einwilligung: nur markiert, kein Wert, kein Zitat; das Modell hat die Stelle nicht gesehen
        JsonNode limitation = field(first, "limitations");
        assertThat(limitation.get("status").asString()).isEqualTo("consent_needed");
        assertThat(limitation.get("value").isNull()).isTrue();
        assertThat(limitation.get("quote").isNull()).isTrue();
        assertThat(field(first, "experience").get("status").asString()).isEqualTo("missing");
        // die eigene Nachricht steht im Verlauf der Person, die erkannten Angaben enthalten die Stelle nicht
        assertThat(first.get("fields").toString()).doesNotContain("Schulter");
        // das Modell formuliert zwei Fragen, im Verlauf steht nur die erste
        String question = lastAssistant(user, first);
        assertThat(question).isEqualTo("Wie lange trainierst du schon?");
        // vor der Bestätigung steht nichts im Profil
        assertThat(count("fitness_profile", user)).isZero();

        JsonNode second = answer(user, id, "Fortgeschritten", "intermediate");
        assertThat(second.at("/pending/kind").asString()).isEqualTo("consent");
        assertThat(second.at("/pending/chips/0/value").asString()).isEqualTo("consent_granted");
        assertThat(lastAssistant(user, second).chars().filter(c -> c == '?').count()).isLessThanOrEqualTo(1);

        JsonNode third = consent(user, id, true);
        assertThat(field(third, "limitations").get("value").get("bodyAreas").get(0).asString()).isEqualTo("shoulder_left");
        assertThat(third.get("consent").asString()).isEqualTo("granted");
        assertThat(third.at("/pending/field").asString()).isEqualTo("gym");
        assertThat(lastAssistant(user, third)).contains("berücksichtige");

        JsonNode summary = answer(user, id, "Reicht so, erstell den Plan", null);
        assertThat(summary.get("status").asString()).isEqualTo("summary");
        String text = lastAssistant(user, summary);
        assertThat(text).contains("Muskelaufbau").contains("3").contains("60").contains("Fortgeschritten");
        assertThat(count("fitness_profile", user)).isZero();
        assertThat(count("limitation", user)).isZero();

        JsonNode confirmed = read(perform(user, post("/api/ai/onboarding/" + id + "/confirm"), null).andExpect(status().isOk()));
        assertThat(confirmed.at("/onboarding/status").asString()).isEqualTo("confirmed");
        assertThat(confirmed.at("/proposal/proposalId").isString()).isTrue();
        assertThat(confirmed.at("/onboarding/proposalId").asString()).isEqualTo(confirmed.at("/proposal/proposalId").asString());

        ProfileService.CoachProfile profile = profiles.coachProfile(user.ownerId());
        assertThat(profile.mainGoal()).isEqualTo("hypertrophy");
        assertThat(profile.experience()).isEqualTo("intermediate");
        assertThat(profile.daysPerWeek()).isEqualTo(3);
        assertThat(profile.sessionMinutes()).isEqualTo(60);
        assertThat(profile.health().orElseThrow().bodyAreas()).containsExactly("shoulder_left");
        assertThat(jdbc.queryForList("select section from setting_provenance where owner_id = ? and origin = 'conversation'", String.class, user.ownerId()))
            .contains("goal", "experience", "availability", "limitations");
        assertThat(jdbc.queryForObject("select quote from setting_provenance where owner_id = ? and section = 'availability'", String.class, user.ownerId())).isNotBlank();
        // die ursprüngliche Nachricht bleibt mit Einwilligung, wie sie war
        assertThat(messages(user, started)).anyMatch(message -> message.contains("linken Schulter"));
        // der erste Vorschlag startet mit Auslöser „erstmalig“ (#107)
        assertThat(
            jdbc.queryForObject("select trigger_kind from plan_proposal where id = ?", String.class, UUID.fromString(confirmed.at("/proposal/proposalId").asString()))
        ).isEqualTo("initial");
    }

    /** „dreimal die Woche nach der Arbeit, etwa eine Stunde“: keine Rückfrage zu Tagen oder Dauer, „nach der Arbeit“ als Notiz. */
    @Test
    void daysAndDurationFromOneAnswer() throws Exception {
        TestUser user = newUser();
        UUID id = id(start(user));
        JsonNode state = answer(user, id, "Dreimal die Woche nach der Arbeit, etwa eine Stunde", null);
        assertThat(field(state, "days_per_week").get("value").asInt()).isEqualTo(3);
        assertThat(field(state, "days_per_week").get("quote").asString()).isEqualTo("Dreimal die Woche");
        assertThat(field(state, "session_minutes").get("value").asInt()).isEqualTo(60);
        assertThat(field(state, "notes").get("value").get(0).asString()).isEqualTo("Trainiert nach der Arbeit");
        assertThat(state.at("/pending/field").asString()).isEqualTo("goal");
        JsonNode next = answer(user, id, "Abnehmen", "fat_loss");
        assertThat(next.at("/pending/field").asString()).isEqualTo("experience");
        JsonNode last = answer(user, id, "Einsteiger", "beginner");
        assertThat(last.at("/pending/field").asString()).isNotIn("days_per_week", "session_minutes", "goal", "experience");
    }

    /** Widersprüche: Ziele, die sich ausschließen, und Tage mal Dauer gegen Wochenzeit, je mit einer Rückfrage geklärt. */
    @Test
    void contradictionsAreClarified() throws Exception {
        TestUser user = newUser();
        UUID id = id(start(user));
        JsonNode goals = answer(user, id, "Ich will abnehmen und gleichzeitig Maximalkraft aufbauen", null);
        assertThat(goals.at("/pending/kind").asString()).isEqualTo("contradiction");
        assertThat(goals.at("/pending/field").asString()).isEqualTo("goals");
        assertThat(field(goals, "goal").get("status").asString()).isEqualTo("missing");
        List<String> chips = new ArrayList<>();
        goals.at("/pending/chips").forEach(chip -> chips.add(chip.get("value").asString()));
        assertThat(chips).contains("fat_loss", "strength");

        JsonNode chosen = answer(user, id, "Kraft", "strength");
        assertThat(field(chosen, "goal").get("value").asString()).isEqualTo("strength");
        assertThat(field(chosen, "secondary_goal").get("value").asString()).isEqualTo("fat_loss");
        assertThat(chosen.at("/pending/field").asString()).isEqualTo("experience");

        answer(user, id, "Anfänger", "beginner");
        JsonNode availability = answer(user, id, "Dreimal die Woche je 90 Minuten, aber nur zwei Stunden pro Woche", null);
        assertThat(availability.at("/pending/kind").asString()).isEqualTo("contradiction");
        assertThat(availability.at("/pending/field").asString()).isEqualTo("availability");
        JsonNode resolved = answer(user, id, "Dann zweimal die Woche je eine Stunde", null);
        assertThat(resolved.at("/pending/kind").asString()).isNotEqualTo("contradiction");
        assertThat(field(resolved, "days_per_week").get("value").asInt()).isEqualTo(2);
        assertThat(field(resolved, "session_minutes").get("value").asInt()).isEqualTo(60);
    }

    /** „Reicht so“ und Annahmen: fehlende Pflichtangaben nach der zweiten Nachfrage oder in der Zusammenfassung genannt. */
    @Test
    void enoughAndAssumptions() throws Exception {
        TestUser user = newUser();
        UUID id = id(start(user));
        JsonNode first = answer(user, id, "Ich will Muskeln aufbauen, dreimal die Woche eine Stunde", null);
        assertThat(first.at("/pending/field").asString()).isEqualTo("experience");
        JsonNode again = answer(user, id, "Schwer zu sagen", null);
        assertThat(again.at("/pending/field").asString()).isEqualTo("experience");
        JsonNode assumed = answer(user, id, "Weiß nicht genau", null);
        assertThat(field(assumed, "experience").get("value").asString()).isEqualTo("beginner");
        assertThat(field(assumed, "experience").get("status").asString()).isEqualTo("assumed");
        assertThat(assumed.at("/pending/field").asString()).isEqualTo("gym");
        assertThat(lastAssistant(user, assumed)).contains("Einsteiger");

        TestUser other = newUser();
        UUID quick = id(start(other));
        answer(other, quick, "Ich will einfach fit bleiben", null);
        JsonNode summary = read(perform(other, post("/api/ai/onboarding/" + quick + "/enough"), null).andExpect(status().isOk()));
        assertThat(summary.get("status").asString()).isEqualTo("summary");
        List<String> assumptions = new ArrayList<>();
        summary.get("assumptions").forEach(a -> assumptions.add(a.asString()));
        assertThat(assumptions).containsExactlyInAnyOrder("experience", "days_per_week", "session_minutes");
        assertThat(lastAssistant(other, summary)).contains("Einsteiger").contains("Allgemeine Fitness");
        // Korrektur durch Antippen
        JsonNode corrected = read(
            perform(other, put("/api/ai/onboarding/" + quick + "/fields/days_per_week"), Map.of("value", 4)).andExpect(status().isOk())
        );
        assertThat(field(corrected, "days_per_week").get("value").asInt()).isEqualTo(4);
        assertThat(field(corrected, "days_per_week").get("status").asString()).isEqualTo("confirmed");
        perform(other, put("/api/ai/onboarding/" + quick + "/fields/days_per_week"), Map.of("value", 9)).andExpect(status().isBadRequest());
        perform(other, put("/api/ai/onboarding/" + quick + "/fields/limitations"), Map.of("value", Map.of("bodyAreas", List.of("neck")))).andExpect(status().isForbidden());
        read(perform(other, post("/api/ai/onboarding/" + quick + "/confirm"), null).andExpect(status().isOk()));
        assertThat(profiles.coachProfile(other.ownerId()).daysPerWeek()).isEqualTo(4);
        assertThat(profiles.coachProfile(other.ownerId()).experience()).isEqualTo("beginner");
        perform(other, post("/api/ai/onboarding/" + quick + "/confirm"), null).andExpect(status().isConflict());
    }

    /** Einwilligung abgelehnt: nichts gespeichert, nicht verwendet und die Stelle in der gespeicherten Nachricht geschwärzt. */
    @Test
    void declinedConsentRedactsTheMessage() throws Exception {
        TestUser user = newUser();
        JsonNode started = start(user);
        UUID id = id(started);
        answer(user, id, AK16, null);
        JsonNode consent = answer(user, id, "Fortgeschritten", "intermediate");
        assertThat(consent.at("/pending/kind").asString()).isEqualTo("consent");
        JsonNode declined = consent(user, id, false);
        assertThat(declined.get("consent").asString()).isEqualTo("declined");
        assertThat(field(declined, "limitations").get("status").asString()).isEqualTo("missing");
        assertThat(lastAssistant(user, declined)).contains("nicht");
        List<String> stored = messages(user, started);
        assertThat(stored).noneMatch(message -> message.contains("Schulter") || message.contains("Probleme"));
        assertThat(stored).anyMatch(message -> message.startsWith("Ich will Muskeln aufbauen") && message.contains("[…]"));

        read(perform(user, post("/api/ai/onboarding/" + id + "/enough"), null).andExpect(status().isOk()));
        read(perform(user, post("/api/ai/onboarding/" + id + "/confirm"), null).andExpect(status().isOk()));
        assertThat(count("limitation", user)).isZero();
        assertThat(count("health_data_consent", user)).isZero();
        assertThat(profiles.coachProfile(user.ownerId()).mainGoal()).isEqualTo("hypertrophy");
        assertThat(jdbc.queryForList("select coalesce(quote, '') from setting_provenance where owner_id = ?", String.class, user.ownerId()))
            .noneMatch(quote -> quote.contains("Schulter"));
    }

    /**
     * Ohne Einwilligung liest auch die Erkennung ohne Modell keine Werte aus Gesundheitsstellen („seit 5 Jahren
     * Knieschmerzen“ sind keine Trainingsjahre); nach einem Widerruf vergisst der Feldstand die Einschränkungen.
     */
    @Test
    void healthPassagesStayOutOfTheStateAndRevocationForgetsThem() throws Exception {
        TestUser user = newUser();
        UUID id = id(start(user));
        JsonNode first = answer(user, id, "Seit 5 Jahren habe ich Knieschmerzen. Ich will Muskeln aufbauen, dreimal die Woche eine Stunde", null);
        assertThat(field(first, "training_years").get("status").asString()).isEqualTo("missing");
        assertThat(field(first, "limitations").get("status").asString()).isEqualTo("consent_needed");
        assertThat(field(first, "days_per_week").get("value").asInt()).isEqualTo(3);
        JsonNode second = answer(user, id, "Fortgeschritten", "intermediate");
        assertThat(second.at("/pending/kind").asString()).isEqualTo("consent");
        JsonNode granted = consent(user, id, true);
        assertThat(field(granted, "limitations").get("value").get("bodyAreas").get(0).asString()).isEqualTo("knee_left");

        UUID consentId = jdbc.queryForObject("select id from health_data_consent where owner_id = ?", UUID.class, user.ownerId());
        Map<String, Object> operation = new java.util.LinkedHashMap<>();
        operation.put("idempotencyKey", UUID.randomUUID());
        operation.put("entity", "health-data-consent");
        operation.put("id", consentId);
        operation.put("op", "UPDATE");
        operation.put("patch", Map.of("revoked", true));
        operation.put("clientTs", java.time.Instant.now());
        JsonNode pushed = read(perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation))).andExpect(status().isOk()));
        assertThat(pushed.at("/results/0/status").asString()).isEqualTo("APPLIED");

        JsonNode revoked = read(perform(user, get("/api/ai/onboarding/" + id), null).andExpect(status().isOk()));
        JsonNode limitation = field(revoked, "limitations");
        assertThat(limitation.get("status").asString()).isEqualTo("missing");
        assertThat(limitation.get("value").isNull()).isTrue();
        assertThat(limitation.get("quote").isNull()).isTrue();
        assertThat(revoked.get("consent").isNull()).isTrue();
        assertThat(jdbc.queryForObject("select state from onboarding_conversation where id = ?", String.class, id)).doesNotContain("Knie");
    }

    /** Korrektur der Einschränkungen (#112, Prüfung): Der Freitext aus dem Gespräch bleibt beim Ändern der Bereiche. */
    @Test
    void correctingLimitationsKeepsTheNote() throws Exception {
        TestUser user = newUser();
        UUID id = id(start(user));
        answer(user, id, "Seit 5 Jahren habe ich Knieschmerzen. Ich will Muskeln aufbauen, dreimal die Woche eine Stunde", null);
        answer(user, id, "Fortgeschritten", "intermediate");
        consent(user, id, true);
        Map<String, Object> value = Map.of("bodyAreas", List.of("knee_left", "knee_right"), "avoidedMovements", List.of(), "note", "  zwickt beim Laufen  ");
        JsonNode corrected = read(perform(user, put("/api/ai/onboarding/" + id + "/fields/limitations"), Map.of("value", value)).andExpect(status().isOk()));
        JsonNode limitation = field(corrected, "limitations").get("value");
        assertThat(limitation.get("bodyAreas")).hasSize(2);
        assertThat(limitation.get("note").asString()).isEqualTo("zwickt beim Laufen");
        JsonNode withoutNote = read(perform(user, put("/api/ai/onboarding/" + id + "/fields/limitations"), Map.of("value", Map.of("bodyAreas", List.of("knee_left")))).andExpect(status().isOk()));
        assertThat(field(withoutNote, "limitations").get("value").has("note")).isFalse();
    }

    /** Fortsetzen auf einem zweiten Gerät; ein abgebrochenes Gespräch schreibt nichts. Fremde Gespräche: 404. */
    @Test
    void continuesOnAnotherDevice() throws Exception {
        TestUser user = newUser();
        UUID id = id(start(user));
        answer(user, id, "Ich will Muskeln aufbauen", null);
        // zweites Gerät: dieselbe Person, Stand vom Server
        JsonNode current = read(perform(user, get("/api/ai/onboarding/current"), null).andExpect(status().isOk()));
        assertThat(id(current)).isEqualTo(id);
        assertThat(current.at("/pending/field").asString()).isEqualTo("experience");
        assertThat(id(start(user))).isEqualTo(id);
        JsonNode next = answer(user, id, "Fortgeschritten", null);
        assertThat(field(next, "goal").get("value").asString()).isEqualTo("hypertrophy");
        assertThat(field(next, "experience").get("value").asString()).isEqualTo("intermediate");
        assertThat(next.at("/pending/field").asString()).isEqualTo("days_per_week");

        expectNotFoundForOtherUser(get("/api/ai/onboarding/" + id));
        expectNotFoundForOtherUser(post("/api/ai/onboarding/" + id + "/enough"));
        // der Chat schreibt nicht in das Gespräch
        perform(user, post("/api/ai/conversations/" + current.get("conversationId").asString() + "/messages"), Map.of("text", "Hallo")).andExpect(status().isNotFound());

        JsonNode cancelled = read(perform(user, post("/api/ai/onboarding/" + id + "/cancel"), null).andExpect(status().isOk()));
        assertThat(cancelled.get("status").asString()).isEqualTo("cancelled");
        assertThat(count("fitness_profile", user)).isZero();
        perform(user, get("/api/ai/onboarding/current"), null).andExpect(status().isNoContent());
        perform(user, post("/api/ai/onboarding/" + id + "/messages"), Map.of("text", "Doch weiter")).andExpect(status().isConflict());
    }

    /**
     * Client (#112): Der Stand trägt den Verlauf und die geschätzte Zahl offener Fragen; die Konversation ist im Spiegel
     * als Erstgespräch gekennzeichnet, und „Chat leeren“ lässt sie stehen.
     */
    @Test
    void stateCarriesHistoryAndStaysOutOfTheChat() throws Exception {
        TestUser user = newUser();
        JsonNode started = start(user);
        UUID id = id(started);
        assertThat(started.get("messages")).hasSize(1);
        assertThat(started.at("/messages/0/role").asString()).isEqualTo("assistant");
        int before = started.get("remaining").asInt();
        assertThat(before).isGreaterThanOrEqualTo(4);

        JsonNode next = answer(user, id, "Ich will Muskeln aufbauen, dreimal die Woche eine Stunde", null);
        assertThat(next.get("messages")).hasSize(3);
        assertThat(next.at("/messages/1/role").asString()).isEqualTo("user");
        assertThat(next.at("/messages/1/content").asString()).contains("Muskeln");
        assertThat(next.at("/messages/2/status").asString()).isEqualTo("done");
        assertThat(next.get("remaining").asInt()).isLessThan(before).isPositive();

        UUID conversationId = UUID.fromString(started.get("conversationId").asString());
        Map<String, Object> mirrored = tx.execute(status -> conversationSync.read(user.ownerId(), conversationId).orElseThrow());
        assertThat(mirrored.get("onboarding")).isEqualTo(true);

        perform(user, delete("/api/ai/conversations"), null).andExpect(status().isNoContent());
        assertThat(read(perform(user, get("/api/ai/onboarding/current"), null).andExpect(status().isOk())).get("id").asString()).isEqualTo(id.toString());

        JsonNode summary = read(perform(user, post("/api/ai/onboarding/" + id + "/enough"), null).andExpect(status().isOk()));
        assertThat(summary.get("remaining").asInt()).isZero();
    }

    /** Formular (#112, FA-ONB-16): dieselben Felder über die Synchronisation, Herkunft „Formular“ statt keiner. */
    @Test
    void formWritesTheProfileWithOriginForm() {
        TestUser user = newUser();
        Map<String, Object> patch = new HashMap<>();
        patch.put("mainGoal", "strength");
        patch.put("daysPerWeek", 3);
        patch.put("origin", "form");
        Instant now = Instant.now();
        Map<String, Instant> clocks = Map.of("mainGoal", now, "daysPerWeek", now, "origin", now);
        tx.executeWithoutResult(status ->
            fitnessProfiles.apply(
                user.ownerId(),
                new SyncOperation(UUID.randomUUID(), FitnessProfileSyncHandler.ENTITY, user.ownerId(), null, SyncOperationType.CREATE, patch, clocks, now)
            )
        );
        assertThat(profiles.coachProfile(user.ownerId()).mainGoal()).isEqualTo("strength");
        assertThat(jdbc.queryForList("select section || ':' || origin from setting_provenance where owner_id = ?", String.class, user.ownerId()))
            .containsExactlyInAnyOrder("goal:form", "availability:form");

        // eine spätere eigene Änderung hebt die Herkunft auf (E-28)
        tx.executeWithoutResult(status ->
            fitnessProfiles.apply(
                user.ownerId(),
                new SyncOperation(UUID.randomUUID(), FitnessProfileSyncHandler.ENTITY, user.ownerId(), null, SyncOperationType.UPDATE, Map.of("mainGoal", "endurance"), Map.of("mainGoal", now.plusSeconds(5)), now.plusSeconds(5))
            )
        );
        assertThat(jdbc.queryForList("select section from setting_provenance where owner_id = ?", String.class, user.ownerId())).containsExactly("availability");
    }

    /** Erneutes Gespräch: gespeicherte Werte als bestätigt vorbelegt, gefragt wird nur nach Änderungen. */
    @Test
    void repeatedConversationAsksOnlyForChanges() throws Exception {
        TestUser user = newUser();
        UUID first = id(start(user));
        answer(user, first, "Ich will Muskeln aufbauen, dreimal die Woche eine Stunde", null);
        answer(user, first, "Fortgeschritten", "intermediate");
        read(perform(user, post("/api/ai/onboarding/" + first + "/enough"), null).andExpect(status().isOk()));
        read(perform(user, post("/api/ai/onboarding/" + first + "/confirm"), null).andExpect(status().isOk()));
        int provenance = jdbc.queryForObject("select count(*) from setting_provenance where owner_id = ?", Integer.class, user.ownerId());

        JsonNode repeated = start(user);
        UUID id = id(repeated);
        assertThat(id).isNotEqualTo(first);
        assertThat(repeated.get("repeated").asBoolean()).isTrue();
        assertThat(repeated.at("/pending/kind").asString()).isEqualTo("changes");
        assertThat(field(repeated, "goal").get("status").asString()).isEqualTo("confirmed");
        assertThat(field(repeated, "days_per_week").get("value").asInt()).isEqualTo(3);
        assertThat(lastAssistant(user, repeated)).contains("geändert");

        JsonNode changed = answer(user, id, "Ich kann jetzt viermal die Woche", null);
        assertThat(changed.get("status").asString()).isEqualTo("summary");
        assertThat(field(changed, "days_per_week").get("value").asInt()).isEqualTo(4);
        read(perform(user, post("/api/ai/onboarding/" + id + "/confirm"), null).andExpect(status().isOk()));
        ProfileService.CoachProfile profile = profiles.coachProfile(user.ownerId());
        assertThat(profile.daysPerWeek()).isEqualTo(4);
        assertThat(profile.mainGoal()).isEqualTo("hypertrophy");
        assertThat(profile.sessionMinutes()).isEqualTo(60);
        // nur der geänderte Abschnitt bekommt eine neue Herkunft
        assertThat(jdbc.queryForObject("select count(*) from setting_provenance where owner_id = ?", Integer.class, user.ownerId())).isEqualTo(provenance);
        assertThat(jdbc.queryForObject("select quote from setting_provenance where owner_id = ? and section = 'availability'", String.class, user.ownerId())).isEqualTo("viermal die Woche");
    }

    // --- Hilfen -----------------------------------------------------------------------------------------------------

    private JsonNode start(TestUser user) throws Exception {
        return read(perform(user, post("/api/ai/onboarding"), null).andExpect(status().isOk()));
    }

    private static UUID id(JsonNode onboarding) {
        return UUID.fromString(onboarding.get("id").asString());
    }

    private JsonNode answer(TestUser user, UUID id, String text, String chip) throws Exception {
        Map<String, Object> body = new HashMap<>();
        body.put("text", text);
        if (chip != null) {
            body.put("chip", chip);
        }
        var response = perform(user, post("/api/ai/onboarding/" + id + "/messages"), body).andReturn().getResponse();
        assertThat(response.getStatus()).as(response.getContentAsString()).isEqualTo(202);
        JsonNode result = json.readTree(response.getContentAsString());
        return finished(user, id, result);
    }

    private JsonNode consent(TestUser user, UUID id, boolean granted) throws Exception {
        JsonNode result = read(
            perform(user, post("/api/ai/onboarding/" + id + "/consent"), Map.of("granted", granted, "version", HealthDataConsent.CURRENT_VERSION)).andExpect(status().isAccepted())
        );
        return finished(user, id, result);
    }

    private JsonNode finished(TestUser user, UUID id, JsonNode result) throws Exception {
        UUID runId = UUID.fromString(result.at("/run/runId").asString());
        await()
            .atMost(Duration.ofSeconds(15))
            .until(() -> List.of("done", "error", "cancelled").contains(jdbc.queryForObject("select status from agent_run where id = ?", String.class, runId)));
        assertThat(jdbc.queryForObject("select status from agent_run where id = ?", String.class, runId)).isEqualTo("done");
        return read(perform(user, get("/api/ai/onboarding/" + id), null).andExpect(status().isOk()));
    }

    private static JsonNode field(JsonNode onboarding, String name) {
        for (JsonNode field : onboarding.get("fields")) {
            if (name.equals(field.get("field").asString())) {
                return field;
            }
        }
        throw new AssertionError("Feld fehlt: " + name);
    }

    private String lastAssistant(TestUser user, JsonNode onboarding) {
        return jdbc.queryForObject(
            "select content from chat_message where owner_id = ? and conversation_id = ? and role = 'assistant' order by sent_at desc, created_at desc limit 1",
            String.class,
            user.ownerId(),
            UUID.fromString(onboarding.get("conversationId").asString())
        );
    }

    private List<String> messages(TestUser user, JsonNode onboarding) {
        return jdbc.queryForList(
            "select content from chat_message where owner_id = ? and conversation_id = ? order by sent_at",
            String.class,
            user.ownerId(),
            UUID.fromString(onboarding.get("conversationId").asString())
        );
    }

    private int count(String table, TestUser user) {
        return jdbc.queryForObject("select count(*) from " + table + " where owner_id = ?", Integer.class, user.ownerId());
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(user.login()).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }
}

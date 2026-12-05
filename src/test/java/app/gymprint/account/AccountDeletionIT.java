package app.gymprint.account;

import static org.assertj.core.api.Assertions.assertThat;

import app.gymprint.account.service.ConsentService;
import app.gymprint.account.service.PrivacyNoticeService;
import app.gymprint.config.KeycloakTestcontainer;
import app.gymprint.example.service.ExampleNoteService;
import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseVisibility;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.nutrition.service.NutritionIds;
import app.gymprint.profile.service.ProfileIds;
import app.gymprint.program.service.ProgramIds;
import app.gymprint.program.service.ProgramService;
import app.gymprint.program.service.TodayWorkoutService;
import app.gymprint.settings.service.ExerciseSettingIds;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.KeycloakBrowser;
import app.gymprint.test.TestIds;
import app.gymprint.test.TestUser;
import dasniko.testcontainers.keycloak.KeycloakContainer;
import jakarta.ws.rs.core.Response;
import java.time.Instant;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.keycloak.admin.client.resource.UsersResource;
import org.keycloak.representations.idm.CredentialRepresentation;
import org.keycloak.representations.idm.UserRepresentation;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.json.JsonMapper;

/**
 * Abnahmekriterium 7 (#52): Nach der Kontolöschung stehen in keiner Tabelle mit {@code owner_id} mehr Zeilen der
 * Person, Profil, Sitzungen und die eigene Einladung sind weg, und Keycloak kennt den Benutzer nicht mehr.
 *
 * <p>Die Tabellen kommen aus {@code information_schema}. Kommt eine neue Tabelle mit {@code owner_id} hinzu, schlägt
 * der Test an, bis er für sie Daten anlegt; fehlt ihr ein {@code UserDataContributor}, bleiben danach Zeilen stehen.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(KeycloakTestcontainer.class)
class AccountDeletionIT extends AbstractRepositoryIT {

    private static final String PASSWORD = "Loeschen-2026!";

    @LocalServerPort
    private int port;

    @Autowired
    private app.gymprint.account.keycloak.KeycloakAdminClient keycloakAdmin;

    @Autowired
    private KeycloakContainer keycloak;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private JsonMapper json;

    @Autowired
    private ConsentService consents;

    @Autowired
    private PrivacyNoticeService notices;

    @Autowired
    private ExampleNoteService notes;

    @Autowired
    private ExerciseRepository exercises;

    @Autowired
    private ProgramService programs;

    @Autowired
    private TodayWorkoutService todayWorkouts;

    @BeforeEach
    void setUp() {
        KeycloakTestcontainer.allowRedirectsTo(keycloak, port);
    }

    @Test
    void deletingTheAccountLeavesNoDataOfThePersonInTheDatabaseOrInKeycloak() throws Exception {
        String username = "loeschen-" + TestIds.id().toString().substring(0, 8);
        String subject = createKeycloakUser(username);
        KeycloakBrowser browser = new KeycloakBrowser(port, keycloak.getAuthServerUrl());
        browser.signIn(username, PASSWORD);
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(200);
        UUID owner = jdbc.queryForObject("select id from user_profile where keycloak_subject = ?", UUID.class, subject);
        TestUser other = newUser();

        // Daten in jeder Tabelle mit owner_id
        consents.accept(owner, notices.currentVersion());
        Map<String, Runnable> creators = new LinkedHashMap<>();
        creators.put("consent_record", () -> {});
        creators.put("user_settings", () -> pushSettings(browser, owner));
        // Übungs- und Geräteeinstellungen (#71)
        UUID rower = Exercise.libraryId("ex-row");
        creators.put("user_exercise_setting", () -> pushOperation(browser, "exercise-setting", ExerciseSettingIds.exerciseSetting(owner, rower), Map.of("exerciseId", rower, "setCount", 3)));
        creators.put("user_equipment_setting", () -> pushOperation(browser, "equipment-setting", ExerciseSettingIds.equipmentSetting(owner, rower, null), Map.of("exerciseId", rower, "entries", List.of(Map.of("name", "Sitz", "value", "5")))));
        creators.put("sync_change", () -> {});
        creators.put("idempotency_key", () -> {});
        creators.put("sync_change_floor", () -> jdbc.update("insert into sync_change_floor (id, owner_id, seq) values (?, ?, 1)", TestIds.id(), owner));
        creators.put("example_note", () -> notes.create(owner, null, "Kniebeugen"));
        UUID proposed = TestIds.id();
        creators.put("exercise", () -> {
            saveExercise(owner, TestIds.id(), "Eigene Übung", false);
            saveExercise(owner, proposed, "Vorgeschlagene Übung", true);
        });
        UUID planId = UUID.randomUUID();
        creators.put("workout_plan", () -> pushPlan(browser, planId));
        creators.put("shared_plan", () -> pushSharedPlan(browser, planId));
        // Trainingsprogramm (#106): Programm mit Version und Tag, Verschiebung, Einstellungen, Protokoll, Variante für heute
        UUID[] programDay = new UUID[1];
        creators.put("training_program", () ->
            programDay[0] = programs
                .activate(owner, new ProgramService.ProgramDraft("Loeschprogramm", "Erklaerung", null, null, null, null, List.of(new ProgramService.DayDraft("Tag A", 1, planId))))
                .days()
                .getFirst()
                .id()
        );
        creators.put("program_version", () -> {});
        creators.put("program_day", () -> {});
        creators.put("program_settings", () -> {});
        creators.put("schedule_override", () -> {
            LocalDate week = LocalDate.of(2026, 11, 23);
            pushOperation(browser, "schedule-override", ProgramIds.scheduleOverride(owner, programDay[0], week), Map.of("programDayId", programDay[0].toString(), "weekStart", week.toString(), "kind", "skipped"));
        });
        creators.put("program_manual_change", () ->
            jdbc.update(
                "insert into program_manual_change (id, version, created_at, updated_at, owner_id, program_day_id, field, after_value, changed_at) values (?, 0, now(), now(), ?, ?, 'weekday', '2', now())",
                UUID.randomUUID(),
                owner,
                programDay[0]
            )
        );
        // Programmvorschlag (#107) mit einer Änderung
        creators.put("plan_proposal", () -> {
            UUID proposal = UUID.randomUUID();
            jdbc.update(
                "insert into plan_proposal (id, version, created_at, updated_at, owner_id, status, trigger_kind, kind, proposed_version, basis, started_at) values (?, 0, now(), now(), ?, 'failed', 'manual', 'new', '{}', '{}', now())",
                proposal,
                owner
            );
            jdbc.update(
                "insert into proposal_change (id, version, created_at, updated_at, owner_id, proposal_id, position, kind, reason, explanation, facts, decision) values (?, 0, now(), now(), ?, ?, 0, 'day', 'new_program', 'Erklaerung', '[]', 'open')",
                UUID.randomUUID(),
                owner,
                proposal
            );
        });
        creators.put("proposal_change", () -> {});
        creators.put("today_workout", () -> assertThat(todayWorkouts.adapt(owner, 30)).isPresent());
        creators.put("active_workout", () -> pushWorkout(browser, "active-workout", Map.of("startedAt", Instant.now().toString(), "planId", planId.toString(), "state", Map.of())));
        creators.put("workout_session", () -> pushWorkout(browser, "workout-session", session(planId)));
        // Sätze hängen an der Einheit, Ereignisse (Outbox) entstehen mit Start und Abschluss
        creators.put("logged_set", () -> {});
        // Bestwerte (#67) entstehen mit dem Abschluss der Einheit
        creators.put("personal_record", () -> {});
        // Wochenwerte (#77) und die Kopie der Person an den Übungen der Einheit entstehen mit dem Abschluss
        creators.put("weekly_stat", () -> {});
        creators.put("session_exercise", () -> {});
        creators.put("domain_event", () -> {});
        // Push-Abonnement eines Geräts (#91)
        creators.put("push_subscription", () ->
            jdbc.update(
                "insert into push_subscription (id, version, created_at, updated_at, owner_id, endpoint, p256dh, auth) values (?, 0, now(), now(), ?, ?, 'p', 'a')",
                UUID.randomUUID(),
                owner,
                "https://push.example.test/" + UUID.randomUUID()
            )
        );
        // Trainingserinnerung (#92): Plan und Protokoll
        creators.put("reminder_schedule", () ->
            jdbc.update("insert into reminder_schedule (owner_id, next_reminder_at, updated_at) values (?, now() + interval '1 day', now())", owner)
        );
        creators.put("reminder_dispatch", () ->
            jdbc.update(
                "insert into reminder_dispatch (id, owner_id, scheduled_at, created_at, outcome) values (?, ?, now(), now(), 'sent')",
                UUID.randomUUID(),
                owner
            )
        );
        // Ernährung (#93): Ziele, ein Eintrag (legt seinen Tag an) und Wasser am Tag
        creators.put("nutrition_goals", () -> pushOperation(browser, "nutrition-goals", owner, Map.of("kcal", 2400)));
        creators.put("food_entry", () ->
            pushOperation(browser, "food-entry", UUID.randomUUID(), Map.of("date", "2026-11-27", "name", "Quark", "kcal", 150, "meal", "snack"))
        );
        creators.put("nutrition_day", () -> pushOperation(browser, "nutrition-day", NutritionIds.day(owner, LocalDate.of(2026, 11, 27)), Map.of("date", "2026-11-27", "waterDeltaMl", 250)));
        // Fitnessprofil (#105): Einwilligung, Profil, Messung, Einschränkung, Vorliebe, Notiz, Herkunft
        creators.put("health_data_consent", () ->
            jdbc.update("insert into health_data_consent (id, version, created_at, updated_at, owner_id, consent_version, granted_at) values (?, 0, now(), now(), ?, 1, now())", UUID.randomUUID(), owner)
        );
        creators.put("fitness_profile", () -> pushOperation(browser, "fitness-profile", owner, Map.of("mainGoal", "strength", "heightCm", 180)));
        creators.put("body_measurement", () ->
            pushOperation(browser, "body-measurement", ProfileIds.bodyMeasurement(owner, LocalDate.of(2026, 11, 27)), Map.of("date", "2026-11-27", "weightKg", 80))
        );
        creators.put("limitation", () -> pushOperation(browser, "limitation", owner, Map.of("bodyAreas", List.of("knee_left"))));
        creators.put("exercise_preference", () -> {
            UUID bench = jdbc.queryForObject("select id from exercise where slug = 'ex-bench-press'", UUID.class);
            pushOperation(browser, "exercise-preference", ProfileIds.exercisePreference(owner, bench), Map.of("exerciseId", bench.toString(), "kind", "favorite"));
        });
        creators.put("training_note", () -> pushOperation(browser, "training-note", UUID.randomUUID(), Map.of("text", "Hindernislauf")));
        creators.put("setting_provenance", () ->
            jdbc.update("insert into setting_provenance (id, version, created_at, updated_at, owner_id, section, origin, recorded_at) values (?, 0, now(), now(), ?, 'goal', 'conversation', now())", UUID.randomUUID(), owner)
        );
        // Kontrahenten-Modus (#115): Profil mit Einwilligung
        creators.put("rival_profile", () ->
            jdbc.update(
                "insert into rival_profile (id, version, created_at, updated_at, owner_id, active, consent_version, consented_at, share_values, hide_details) values (?, 0, now(), now(), ?, true, 1, now(), true, false)",
                owner,
                owner
            )
        );
        // Kopplung (#116): Anzeige, Token als Vorgang mit der anderen Person als Scanner, Fehlversuch, Verbindungen und
        // eine Sperre gegen die Person (beide ohne owner_id, aber mit Fremdschlüssel auf das Profil)
        UUID displayId = UUID.randomUUID();
        creators.put("rival_pairing_display", () ->
            jdbc.update("insert into rival_pairing_display (id, owner_id, started_at, ends_at) values (?, ?, now(), now() + interval '5 minutes')", displayId, owner)
        );
        creators.put("rival_pairing_token", () -> {
            jdbc.update(
                "insert into rival_pairing_token (id, owner_id, display_id, kind, value_hash, expires_at, redeemed_at, scanner_id, confirm_deadline, created_at) values (?, ?, ?, 'qr', 'h', now(), now(), ?, now() + interval '2 minutes', now())",
                UUID.randomUUID(),
                owner,
                displayId,
                other.ownerId()
            );
            UUID[] pair = app.gymprint.rival.repository.RivalConnectionStore.order(owner, other.ownerId());
            jdbc.update("insert into rival_connection (id, person_a, person_b, status, connected_at, created_at, updated_at) values (?, ?, ?, 'confirmed', now(), now(), now())", UUID.randomUUID(), pair[0], pair[1]);
            UUID blocker = newOwner();
            UUID[] blockedPair = app.gymprint.rival.repository.RivalConnectionStore.order(owner, blocker);
            jdbc.update(
                "insert into rival_connection (id, person_a, person_b, status, blocked_by, connected_at, created_at, updated_at) values (?, ?, ?, 'blocked', ?, now(), now(), now())",
                UUID.randomUUID(),
                blockedPair[0],
                blockedPair[1],
                blocker
            );
        });
        creators.put("rival_pairing_failure", () -> jdbc.update("insert into rival_pairing_failure (id, owner_id, failed_at) values (?, ?, now())", UUID.randomUUID(), owner));
        // Mitteilungen (#118): eigene Mitteilung mit Bestleistung und Zustellung an die andere Person, dazu eine Mitteilung
        // der anderen Person mit Zustellung an die Person (ohne owner_id, mit Fremdschlüssel auf das Profil)
        UUID rivalEventId = UUID.randomUUID();
        creators.put("rival_event", () -> {
            jdbc.update(
                "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, status, published_at, created_at) values (?, ?, 'record', ?, now(), 'published', now(), now())",
                rivalEventId,
                owner,
                UUID.randomUUID()
            );
            jdbc.update("insert into rival_delivery (id, event_id, recipient_id, status, created_at) values (?, ?, ?, 'sent', now())", UUID.randomUUID(), rivalEventId, other.ownerId());
            UUID foreignEvent = UUID.randomUUID();
            jdbc.update(
                "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, status, published_at, created_at) values (?, ?, 'started', ?, now(), 'published', now(), now())",
                foreignEvent,
                other.ownerId(),
                UUID.randomUUID()
            );
            jdbc.update("insert into rival_delivery (id, event_id, recipient_id, status, created_at) values (?, ?, ?, 'sent', now())", UUID.randomUUID(), foreignEvent, owner);
        });
        creators.put("rival_event_record", () ->
            jdbc.update(
                "insert into rival_event_record (id, event_id, owner_id, set_id, kind, exercise_id, value, unit, position) values (?, ?, ?, ?, 'heaviest_weight', ?, 85, 'kg', 0)",
                UUID.randomUUID(),
                rivalEventId,
                owner,
                UUID.randomUUID(),
                UUID.randomUUID()
            )
        );
        // Reaktionen (#119): eigene Reaktion auf eine Mitteilung der anderen Person, Reaktion der anderen Person auf die
        // eigene Mitteilung (verschwindet mit ihr) und ein Zeitpunkt für die Grenze je Stunde
        UUID reactedEvent = UUID.randomUUID();
        creators.put("rival_reaction", () -> {
            jdbc.update(
                "insert into rival_event (id, owner_id, kind, workout_id, occurred_at, status, published_at, created_at) values (?, ?, 'started', ?, now(), 'published', now(), now())",
                reactedEvent,
                other.ownerId(),
                UUID.randomUUID()
            );
            String reaction =
                "insert into rival_reaction (id, event_id, owner_id, template_id, variant, emoji, text_de, text_en, version, status, reacted_at, created_at) values (?, ?, ?, '5a1c0001-0000-4000-8000-000000000001', 'neutral', null, 'Viel Erfolg!', 'Good luck!', 1, 'sent', now(), now())";
            jdbc.update(reaction, UUID.randomUUID(), reactedEvent, owner);
            jdbc.update(reaction, UUID.randomUUID(), rivalEventId, other.ownerId());
        });
        creators.put("rival_reaction_send", () -> jdbc.update("insert into rival_reaction_send (id, owner_id, sent_at) values (?, ?, now())", UUID.randomUUID(), owner));
        // KI-Trainer (#98): Konversation mit Nachricht, Werkzeugaufruf, Lauf und Tageszähler
        UUID conversationId = UUID.randomUUID();
        UUID chatMessageId = UUID.randomUUID();
        creators.put("conversation", () ->
            jdbc.update("insert into conversation (id, version, created_at, updated_at, owner_id, last_activity_at) values (?, 0, now(), now(), ?, now())", conversationId, owner)
        );
        creators.put("chat_message", () ->
            jdbc.update(
                "insert into chat_message (id, version, created_at, updated_at, owner_id, conversation_id, role, content, sent_at, status) values (?, 0, now(), now(), ?, ?, 'assistant', 'Hallo', now(), 'done')",
                chatMessageId,
                owner,
                conversationId
            )
        );
        // Erstgespräch (#111) an der Konversation
        creators.put("onboarding_conversation", () ->
            jdbc.update(
                "insert into onboarding_conversation (id, version, created_at, updated_at, owner_id, conversation_id, status, repeated, questions, state, started_at) values (?, 0, now(), now(), ?, ?, 'running', false, 0, '{}', now())",
                UUID.randomUUID(),
                owner,
                conversationId
            )
        );
        creators.put("tool_invocation", () ->
            jdbc.update(
                "insert into tool_invocation (id, version, created_at, updated_at, owner_id, message_id, tool_name, success) values (?, 0, now(), now(), ?, ?, 'get_plans', true)",
                UUID.randomUUID(),
                owner,
                chatMessageId
            )
        );
        // Websuche (#102): offene Vorschau einer Übung an der Nachricht
        creators.put("exercise_proposal", () ->
            jdbc.update(
                "insert into exercise_proposal (id, version, created_at, updated_at, owner_id, message_id, status, definition, source_links, expires_at) values (?, 0, now(), now(), ?, ?, 'open', '{}', '[]', now() + interval '7 days')",
                UUID.randomUUID(),
                owner,
                chatMessageId
            )
        );
        creators.put("agent_run", () ->
            jdbc.update(
                "insert into agent_run (id, version, created_at, updated_at, owner_id, conversation_id, message_id, task, priority, status, queued_at) values (?, 0, now(), now(), ?, ?, ?, 'chat', 0, 'done', now())",
                UUID.randomUUID(),
                owner,
                conversationId,
                chatMessageId
            )
        );
        creators.put("ai_usage_cost", () ->
            jdbc.update(
                "insert into ai_usage_cost (owner_id, usage_date, kind, model, calls, input_tokens, cache_write_tokens, cache_read_tokens, output_tokens, cost_micros, unpriced_calls, currency, updated_at) values (?, current_date, 'chat', 'm', 1, 1, 0, 0, 1, 1, 0, 'USD', now())",
                owner
            )
        );
        // Abrechnung (#255): Konto ohne Kundennummer (Abrechnung im Test aus), Zeitraum ohne Weitergabe, Meldung, Rechnung
        creators.put("billing_account", () ->
            jdbc.update(
                "insert into billing_account (id, owner_id, status, carry_micros, deferred_months, open_cents, created_at, updated_at) values (?, ?, 'none', 0, 0, 0, now(), now())",
                UUID.randomUUID(),
                owner
            )
        );
        creators.put("billing_exemption", () ->
            jdbc.update("insert into billing_exemption (id, owner_id, starts_on, created_at) values (?, ?, current_date, now())", UUID.randomUUID(), owner)
        );
        creators.put("billing_usage_report", () ->
            jdbc.update(
                "insert into billing_usage_report (owner_id, usage_date, cost_micros, currency, eur_micros, cents, identifier, status, created_at) values (?, current_date, 1, 'USD', 1, 0, ?, 'empty', now())",
                owner,
                UUID.randomUUID()
            )
        );
        creators.put("billing_invoice", () ->
            jdbc.update(
                "insert into billing_invoice (id, owner_id, ai_cents, fee_cents, outcome, status, created_at) values (?, ?, 0, 0, 'skipped', 'draft', now())",
                "in_" + UUID.randomUUID(),
                owner
            )
        );
        creators.put("ai_usage_day", () ->
            jdbc.update("insert into ai_usage_day (owner_id, usage_date, runs, updated_at) values (?, current_date, 1, now())", owner)
        );
        // Gyms (#80): angelegtes Gym (zählt für das Tageslimit), festes Gym als Vorliebe, Ausschluss von der Gym-Pflege
        UUID gymId = UUID.randomUUID();
        creators.put("gym_contribution_count", () -> pushCommunity(browser, gymId, Map.of("name", "Loeschgym " + username, "city", "Ort " + username, "country", "DE")));
        creators.put("user_gym_preference", () -> pushOperation(browser, "gym-preference", owner, Map.of("homeGymId", gymId.toString())));
        creators.put("gym_contribution_ban", () ->
            jdbc.update(
                "insert into gym_contribution_ban (id, version, created_at, updated_at, owner_id, reason, until) values (?, 0, now(), now(), ?, 'Test', now() - interval '1 day')",
                UUID.randomUUID(),
                owner
            )
        );
        // Homegyms (#89): eigenes Homegym mit Link und einer Mitnutzerin, dazu die Mitnutzung eines fremden Homegyms
        UUID homegym = UUID.randomUUID();
        UUID foreignHomegym = UUID.randomUUID();
        creators.put("gym_share", () -> {
            pushCommunity(browser, homegym, Map.of("kind", "home", "name", "Keller " + username, "timeZone", "Europe/Berlin"));
            pushOperation(browser, "gym-share", UUID.randomUUID(), Map.of("gymId", homegym.toString(), "tokenHash", "a".repeat(63) + "1", "permission", "view", "revoked", false));
            jdbc.update(
                "insert into gym_member (id, version, created_at, updated_at, owner_id, gym_id, permission, joined_at) values (?, 0, now(), now(), ?, ?, 'view', now())",
                UUID.randomUUID(),
                other.ownerId(),
                homegym
            );
        });
        creators.put("gym_member", () -> {
            jdbc.update(
                """
                insert into gym (id, version, created_at, updated_at, name, time_zone, kind, home_owner_id, search_name, search_city, search_text)
                values (?, 0, now(), now(), 'Fremd', 'UTC', 'home', ?, 'fremd', '', 'fremd')""",
                foreignHomegym,
                other.ownerId()
            );
            jdbc.update(
                "insert into gym_member (id, version, created_at, updated_at, owner_id, gym_id, permission, joined_at) values (?, 0, now(), now(), ?, ?, 'edit', now())",
                UUID.randomUUID(),
                owner,
                foreignHomegym
            );
        });
        creators.values().forEach(Runnable::run);
        notes.create(other.ownerId(), null, "Fremd");
        // Einladung, mit der die Person kam (enthält ihre E-Mail), und eine, die sie verschickt hat
        UUID received = insertInvitation(username + "@example.org", null, subject);
        UUID sent = insertInvitation("gast-" + username + "@example.org", owner, null);

        Set<String> ownerTables = ownerTables();
        assertThat(ownerTables)
            .as("Neue Tabelle mit owner_id: hier Testdaten anlegen und einen UserDataContributor ergänzen")
            .isEqualTo(new TreeSet<>(creators.keySet()));
        for (String table : ownerTables) {
            assertThat(rows(table, owner)).as("Testdaten in %s", table).isPositive();
        }
        assertThat(sessionsOf(subject)).isPositive();

        assertThat(browser.send("DELETE", "/api/account", null).statusCode()).isEqualTo(204);

        for (String table : ownerTables) {
            assertThat(rows(table, owner)).as("Zeilen der Person in %s", table).isZero();
        }
        assertThat(jdbc.queryForObject("select count(*) from user_profile where id = ? or keycloak_subject = ?", Long.class, owner, subject)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from invitation where id = ?", Long.class, received)).isZero();
        assertThat(jdbc.queryForObject("select invited_by from invitation where id = ?", UUID.class, sent)).isNull();
        assertThat(sessionsOf(subject)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from account_deletion where keycloak_user_id = ?", Long.class, subject)).isZero();
        assertThat(users().search(username, true)).isEmpty();

        // Die Sitzung ist beendet, eine neue Anmeldung nicht mehr möglich
        assertThat(browser.get("/api/account").statusCode()).isEqualTo(401);
        KeycloakBrowser again = new KeycloakBrowser(port, keycloak.getAuthServerUrl());
        assertThat(again.submitLogin(again.loginPage().body(), username, PASSWORD).statusCode()).isEqualTo(200);

        // Daten anderer Personen bleiben
        assertThat(rows("example_note", other.ownerId())).isOne();
        assertThat(rows("consent_record", other.ownerId())).isOne();
        // Angelegte Gyms bleiben für alle, ohne Personenbezug (FA-GYM-01, E-19)
        assertThat(jdbc.queryForObject("select count(*) from gym where id = ? and created_by is null", Long.class, gymId)).isOne();
        // Eigene Homegyms sind gelöscht markiert, ohne Namen; die Mitnutzerin hat keinen Zugriff mehr (#89)
        assertThat(jdbc.queryForObject("select count(*) from gym where id = ? and deleted_at is not null and home_owner_id is null and name = 'Homegym'", Long.class, homegym)).isOne();
        assertThat(rows("gym_member", other.ownerId())).isZero();
        // Zustellungen an die Person sind weg, die Mitteilung der anderen Person bleibt (#118)
        assertThat(jdbc.queryForObject("select count(*) from rival_delivery where recipient_id = ?", Long.class, owner)).isZero();
        assertThat(rows("rival_event", other.ownerId())).isEqualTo(2);
        // Reaktionen der anderen Person auf eigene Mitteilungen sind mit ihnen weg (#119)
        assertThat(rows("rival_reaction", other.ownerId())).isZero();
        // Verbindungen und Sperren mit der Person sind weg (#116)
        assertThat(jdbc.queryForObject("select count(*) from rival_connection where person_a = ? or person_b = ?", Long.class, owner, owner)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from gym where id = ? and deleted_at is null", Long.class, foreignHomegym)).isOne();
        // Vorgeschlagene Übungen bleiben für alle, ohne Eigentümer (Klärung #23 Punkt 11)
        assertThat(exercises.findByIdAndVisibility(proposed, ExerciseVisibility.PUBLIC))
            .hasValueSatisfying(exercise -> assertThat(exercise.getOwnerId()).isNull());
    }

    private void saveExercise(UUID owner, UUID id, String name, boolean propose) {
        Exercise exercise = Exercise.member(id, owner);
        exercise.changeNameDe(name);
        exercise.changeNameEn(name);
        exercise.changeCategory(Category.PULL);
        exercise.changeMovementPattern(MovementPattern.HORIZONTAL_PRESS);
        exercise.changeEquipment(Equipment.BARBELL);
        exercise.changeMuscleGroups(List.of(MuscleGroup.CHEST));
        exercise.changeDefaultTrackingType(TrackingType.REPS_WEIGHT);
        exercise.changeTrackingTypes(List.of(TrackingType.REPS_WEIGHT));
        if (propose) {
            exercise.propose(java.time.Instant.now());
        }
        exercises.saveAndFlush(exercise);
    }

    /** Über die App wie ein Gerät: legt user_settings, sync_change und idempotency_key an. */
    /** Plan mit Übung und Satz; Planübungen, Sätze und Fassungen hängen am Plan (#58). */
    private void pushPlan(KeycloakBrowser browser, UUID planId) {
        Map<String, Object> exercise = Map.of(
            "id",
            UUID.randomUUID(),
            "exerciseId",
            Exercise.libraryId("ex-bench-press"),
            "sets",
            List.of(Map.of("weightKg", 60, "reps", 8, "restSeconds", 90))
        );
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "plan");
        op.put("id", planId);
        op.put("op", "CREATE");
        op.put("patch", Map.of("name", "Push", "exercises", List.of(exercise)));
        op.put("clientTs", Instant.now());
        try {
            var response = browser.send("POST", "/api/sync/push", json.writeValueAsString(Map.of("operations", List.of(op))));
            assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
            assertThat(response.body()).contains("APPLIED");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    /** Link auf den Plan (#62); gespeichert ist nur die Prüfsumme eines Tokens. */
    private void pushSharedPlan(KeycloakBrowser browser, UUID planId) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "shared-plan");
        op.put("id", UUID.randomUUID());
        op.put("op", "CREATE");
        op.put("patch", Map.of("planId", planId.toString(), "tokenHash", "a".repeat(48) + TestIds.id().toString().replace("-", "").substring(0, 16)));
        op.put("clientTs", Instant.now());
        try {
            var response = browser.send("POST", "/api/sync/push", json.writeValueAsString(Map.of("operations", List.of(op))));
            assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
            assertThat(response.body()).contains("APPLIED");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    /** Einheit mit einer Übung und einem Satz (#64). */
    private static Map<String, Object> session(UUID planId) {
        Map<String, Object> set = Map.of("id", UUID.randomUUID().toString(), "weightKg", 60, "reps", 8);
        Map<String, Object> exercise = Map.of(
            "id",
            UUID.randomUUID().toString(),
            "exerciseId",
            Exercise.libraryId("ex-bench-press").toString(),
            "exerciseName",
            "Bankdrücken",
            "trackingType",
            "reps_weight",
            "sets",
            List.of(set)
        );
        Instant start = Instant.now().minusSeconds(3600);
        return Map.of("planId", planId.toString(), "planName", "Push", "startedAt", start.toString(), "endedAt", start.plusSeconds(1800).toString(), "exercises", List.of(exercise));
    }

    /** Aktives Training bzw. Einheit über die Synchronisation (#64). */
    private void pushWorkout(KeycloakBrowser browser, String entity, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", UUID.randomUUID());
        op.put("op", "CREATE");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        try {
            var response = browser.send("POST", "/api/sync/push", json.writeValueAsString(Map.of("operations", List.of(op))));
            assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
            assertThat(response.body()).contains("APPLIED");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private void pushOperation(KeycloakBrowser browser, String entity, UUID id, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("op", "CREATE");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        try {
            var response = browser.send("POST", "/api/sync/push", json.writeValueAsString(Map.of("operations", List.of(op))));
            assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
            assertThat(response.body()).contains("APPLIED");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private void pushCommunity(KeycloakBrowser browser, UUID id, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "gym");
        op.put("id", id);
        op.put("op", "COMMUNITY");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        try {
            var response = browser.send("POST", "/api/sync/push", json.writeValueAsString(Map.of("operations", List.of(op))));
            assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
            assertThat(response.body()).contains("APPLIED");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private void pushSettings(KeycloakBrowser browser, UUID owner) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "settings");
        op.put("id", owner);
        op.put("op", "CREATE");
        op.put("patch", Map.of("weightUnit", "lb"));
        op.put("clientTs", Instant.now());
        try {
            var response = browser.send("POST", "/api/sync/push", json.writeValueAsString(Map.of("operations", List.of(op))));
            assertThat(response.statusCode()).as(response.body()).isEqualTo(200);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    private Set<String> ownerTables() {
        return new TreeSet<>(
            jdbc.queryForList(
                "select table_name from information_schema.columns where table_schema = current_schema() and column_name = 'owner_id'",
                String.class
            )
        );
    }

    private long rows(String table, UUID owner) {
        // Tabellennamen kommen aus information_schema, nicht aus Eingaben
        return jdbc.queryForObject("select count(*) from " + table + " where owner_id = ?", Long.class, owner);
    }

    private long sessionsOf(String subject) {
        return jdbc.queryForObject("select count(*) from http_session where principal_name = ?", Long.class, subject);
    }

    private UUID insertInvitation(String email, UUID invitedBy, String keycloakUserId) {
        UUID id = TestIds.id();
        jdbc.update(
            """
            insert into invitation (id, version, created_at, updated_at, email, invited_by, by_admin, status, keycloak_user_id, sent_at, expires_at)
            values (?, 0, now(), now(), ?, ?, false, ?, ?, now(), now() + interval '7 days')
            """,
            id,
            email,
            invitedBy,
            keycloakUserId == null ? "OPEN" : "ACCEPTED",
            keycloakUserId
        );
        return id;
    }

    /** Abgleich nach einer Wiederherstellung (#125): alle Benutzer seitenweise, auch über mehrere Seiten. */
    @Test
    void listsAllKeycloakUsersPageByPage() {
        String first = createKeycloakUser("liste-" + UUID.randomUUID().toString().substring(0, 8));
        String second = createKeycloakUser("liste-" + UUID.randomUUID().toString().substring(0, 8));

        java.util.Set<String> ids = keycloakAdmin.allUserIds(1);

        assertThat(ids).contains(first, second).hasSize(users().count());
        users().delete(first).close();
        users().delete(second).close();
    }

    private String createKeycloakUser(String username) {
        UserRepresentation user = new UserRepresentation();
        user.setUsername(username);
        user.setEmail(username + "@example.org");
        user.setFirstName("Lena");
        user.setLastName("Löschen");
        user.setEnabled(true);
        user.setEmailVerified(true);
        CredentialRepresentation password = new CredentialRepresentation();
        password.setType(CredentialRepresentation.PASSWORD);
        password.setValue(PASSWORD);
        password.setTemporary(false);
        user.setCredentials(List.of(password));
        try (Response response = users().create(user)) {
            assertThat(response.getStatus()).isEqualTo(201);
            String path = response.getLocation().getPath();
            return path.substring(path.lastIndexOf('/') + 1);
        }
    }

    private UsersResource users() {
        return keycloak.getKeycloakAdminClient().realm(KeycloakTestcontainer.REALM).users();
    }
}

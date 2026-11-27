package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #90: Moderation gemeldeter Änderungen (Rückgängig, So lassen), Zusammenführen, Sperren,
 * Ausschluss mit Pseudonym, Hinweise der Auffälligkeitserkennung, Geräteprüfung und Gerätekatalog, eigene Mitwirkung
 * und 403 ohne Administratorrolle.
 */
class GymModerationIT extends AbstractRepositoryIT {

    private static final UUID ROW = Exercise.libraryId("ex-row");
    private static final UUID ADDUCTOR = Exercise.libraryId("ex-adductor");

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void aReportedChangeShowsBeforeAndAfterAndCanBeRevertedOrKept() throws Exception {
        TestUser member = newUser();
        TestUser reporter = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID gym = gym(member, "Moderation " + token);
        UUID item = device(member, gym, "Kabelzug " + token, ROW);
        perform(member, patch("/api/gym-equipment/" + item), Map.of("quantity", 5)).andExpect(status().isOk());
        UUID change = latestChange(gym);
        UUID report = reportChange(reporter, gym, change, "wrong_data");

        String raw = perform(admin(admin), get("/api/admin/gyms/moderation"), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        assertThat(raw).as("keine Person nach außen").doesNotContain(member.ownerId().toString()).doesNotContain(reporter.ownerId().toString());
        JsonNode entry = find(json.readTree(raw).get("reports"), report);
        assertThat(entry.get("gym").get("name").asString()).isEqualTo("Moderation " + token);
        assertThat(entry.get("reason").asString()).isEqualTo("wrong_data");
        assertThat(entry.get("change").get("oldValue").get("quantity").asInt()).isOne();
        assertThat(entry.get("change").get("newValue").get("quantity").asInt()).isEqualTo(5);
        assertThat(entry.get("change").get("equipmentName").asString()).isEqualTo("Kabelzug " + token);
        String pseudonym = entry.get("subject").get("pseudonym").asString();
        assertThat(pseudonym).matches("P-[2-9A-Z]{6}");
        assertThat(entry.get("subject").get("otherChanges").asLong()).as("Gym, Gerät, Datensatz angelegt").isGreaterThanOrEqualTo(2);

        // Rückgängig: alter Wert, im Verlauf „von der Administration“, im Protokoll, ohne Tageslimit
        JsonNode reverted = read(perform(admin(admin), post("/api/admin/gyms/reports/" + report + "/revert"), Map.of()).andExpect(status().isOk()));
        assertThat(reverted.get("resolution").asString()).isEqualTo("reverted");
        assertThat(quantity(member, gym, item)).isOne();
        JsonNode history = read(perform(member, get("/api/gyms/" + gym + "/changes?size=1"), null).andExpect(status().isOk())).get("items").get(0);
        assertThat(history.get("revertsId").asString()).isEqualTo(change.toString());
        assertThat(history.get("byAdmin").asBoolean()).isTrue();
        assertThat(audit("gym.report.revert", report)).isOne();
        assertThat(changesToday(admin)).as("Moderation zählt nicht für das Tageslimit").isZero();
        perform(admin(admin), post("/api/admin/gyms/reports/" + report + "/keep"), null)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.gym.moderationClosed"));

        // So lassen: Meldung zu, Wert bleibt, Eintrag im Verlauf
        perform(member, patch("/api/gym-equipment/" + item), Map.of("quantity", 3)).andExpect(status().isOk());
        UUID second = reportChange(reporter, gym, latestChange(gym), "vandalism");
        JsonNode kept = read(perform(admin(admin), post("/api/admin/gyms/reports/" + second + "/keep"), null).andExpect(status().isOk()));
        assertThat(kept.get("resolution").asString()).isEqualTo("kept");
        assertThat(quantity(member, gym, item)).isEqualTo(3);
        JsonNode keptEntry = read(perform(member, get("/api/gyms/" + gym + "/changes?size=1"), null).andExpect(status().isOk())).get("items").get(0);
        assertThat(keptEntry.get("kind").asString()).isEqualTo("moderation-kept");
        assertThat(keptEntry.get("byAdmin").asBoolean()).isTrue();
        assertThat(audit("gym.report.keep", second)).isOne();
        JsonNode queue = read(perform(admin(admin), get("/api/admin/gyms/moderation"), null).andExpect(status().isOk()));
        assertThat(ids(queue.get("reports"))).doesNotContain(report.toString(), second.toString());
    }

    @Test
    void aBannedPersonCannotChangeGymsUntilTheBanIsLiftedAndAdminsOnlySeeAPseudonym() throws Exception {
        TestUser member = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID gym = gym(member, "Ausschluss " + token);
        UUID item = device(member, gym, "Bank " + token, ROW);
        UUID report = reportChange(newUser(), gym, latestChange(gym), "vandalism");
        String pseudonym = find(read(perform(admin(admin), get("/api/admin/gyms/moderation"), null)).get("reports"), report).get("subject").get("pseudonym").asString();

        Instant until = Instant.now().plus(7, ChronoUnit.DAYS);
        JsonNode ban = read(
            perform(admin(admin), post("/api/admin/gyms/bans"), Map.of("pseudonym", pseudonym, "reason", "Mutwillige Änderungen", "until", until.toString())).andExpect(
                status().isCreated()
            )
        );
        assertThat(ban.get("pseudonym").asString()).isEqualTo(pseudonym);
        assertThat(ban.toString()).doesNotContain(member.ownerId().toString());
        perform(member, patch("/api/gym-equipment/" + item), Map.of("quantity", 2))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.gym.banned"));
        JsonNode bans = read(perform(admin(admin), get("/api/admin/gyms/bans"), null).andExpect(status().isOk()));
        assertThat(ids(bans)).contains(ban.get("id").asString());
        JsonNode subject = find(read(perform(admin(admin), get("/api/admin/gyms/moderation"), null)).get("reports"), report).get("subject");
        assertThat(subject.get("banned").asBoolean()).isTrue();

        // In der Vergangenheit endende Ausschlüsse und unbekannte Pseudonyme gibt es nicht
        perform(admin(admin), post("/api/admin/gyms/bans"), Map.of("pseudonym", pseudonym, "reason", "x", "until", Instant.now().minusSeconds(60).toString())).andExpect(
            status().isBadRequest()
        );
        perform(admin(admin), post("/api/admin/gyms/bans"), Map.of("pseudonym", "P-ZZZZZZ", "reason", "x")).andExpect(status().isNotFound());

        // Nach Ablauf (hier: aufgehoben) geht es wieder
        perform(admin(admin), post("/api/admin/gyms/bans/" + ban.get("id").asString() + "/lift"), null).andExpect(status().isNoContent());
        perform(member, patch("/api/gym-equipment/" + item), Map.of("quantity", 2)).andExpect(status().isOk());
        assertThat(audit("gym.ban", UUID.fromString(ban.get("id").asString()))).isOne();
    }

    @Test
    void aBlockedGymIsVisibleButNotChangeable() throws Exception {
        TestUser member = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID gym = gym(member, "Gesperrt " + token);
        UUID item = device(member, gym, "Rudergerät " + token, ROW);

        JsonNode blocked = read(perform(admin(admin), post("/api/admin/gyms/" + gym + "/block"), Map.of("blocked", true)).andExpect(status().isOk()));
        assertThat(blocked.get("status").asString()).isEqualTo("blocked");
        assertThat(read(perform(member, get("/api/gyms/" + gym), null).andExpect(status().isOk())).get("status").asString()).isEqualTo("blocked");
        perform(member, patch("/api/gym-equipment/" + item), Map.of("quantity", 2)).andExpect(status().isConflict());
        perform(member, patch("/api/gyms/" + gym), Map.of("name", "Neu " + token)).andExpect(status().isConflict());
        JsonNode history = read(perform(member, get("/api/gyms/" + gym + "/changes?size=1"), null)).get("items").get(0);
        assertThat(history.get("kind").asString()).isEqualTo("gym-blocked");
        assertThat(history.get("byAdmin").asBoolean()).isTrue();

        perform(admin(admin), post("/api/admin/gyms/" + gym + "/block"), Map.of("blocked", false)).andExpect(status().isOk());
        perform(member, patch("/api/gym-equipment/" + item), Map.of("quantity", 2)).andExpect(status().isOk());
        assertThat(audit("gym.block", gym)).isOne();
        assertThat(audit("gym.unblock", gym)).isOne();
    }

    @Test
    void mergingMovesPreferencesEquipmentAndHistoryAndTheOldGymRedirects() throws Exception {
        TestUser member = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID source = gym(member, "Dublette " + token);
        UUID target = gym(member, "Original " + token);
        UUID shared = model(member, "Beinpresse " + token, ADDUCTOR);
        UUID inSource = adopt(member, source, shared);
        UUID inTarget = adopt(member, target, shared);
        perform(member, patch("/api/gym-equipment/" + inSource), Map.of("quantity", 3)).andExpect(status().isOk());
        UUID onlySource = device(member, source, "Rudergerät " + token, ROW);
        UUID report = reportGym(newUser(), source, "duplicate");
        jdbc.update(
            "insert into user_gym_preference (id, version, created_at, updated_at, owner_id, home_gym_id) values (?, 0, now(), now(), ?, ?) on conflict (id) do update set home_gym_id = excluded.home_gym_id",
            member.ownerId(),
            member.ownerId(),
            source
        );
        jdbc.update("insert into user_gym_favorite (preference_id, position, gym_id) values (?, 0, ?)", member.ownerId(), source);
        jdbc.update(
            "insert into user_equipment_setting (id, version, created_at, updated_at, owner_id, exercise_id, gym_id, gym_equipment_id, field_clock) values (?, 0, now(), now(), ?, ?, ?, ?, '{}')",
            UUID.randomUUID(),
            member.ownerId(),
            ADDUCTOR,
            source,
            inSource
        );
        UUID workout = UUID.randomUUID();
        jdbc.update(
            "insert into active_workout (id, version, created_at, updated_at, owner_id, started_at, state, gym_id, without_gym, field_clock) values (?, 0, now(), now(), ?, now(), '{}', ?, false, '{}')",
            workout,
            member.ownerId(),
            source
        );

        JsonNode result = read(perform(admin(admin), post("/api/admin/gyms/" + source + "/merge"), Map.of("targetId", target)).andExpect(status().isOk()));
        assertThat(result.get("movedEquipment").asInt()).isOne();
        assertThat(result.get("combinedEquipment").asInt()).isOne();

        // Das alte Gym leitet um
        JsonNode redirected = read(perform(member, get("/api/gyms/" + source), null).andExpect(status().isOk()));
        assertThat(redirected.get("id").asString()).isEqualTo(target.toString());
        assertThat(jdbc.queryForObject("select status from gym where id = ?", String.class, source)).isEqualTo("merged");
        // Festes Gym und Favoriten zeigen auf das Ziel
        assertThat(jdbc.queryForObject("select home_gym_id from user_gym_preference where id = ?", UUID.class, member.ownerId())).isEqualTo(target);
        assertThat(jdbc.queryForList("select gym_id from user_gym_favorite where preference_id = ?", UUID.class, member.ownerId())).containsExactly(target);
        // Geräteeinstellung (neue ID im Ziel, verknüpftes Gerät im Ziel) und aktives Training
        assertThat(jdbc.queryForList("select gym_id from user_equipment_setting where owner_id = ?", UUID.class, member.ownerId())).containsExactly(target);
        assertThat(jdbc.queryForObject("select gym_equipment_id from user_equipment_setting where owner_id = ?", UUID.class, member.ownerId())).isEqualTo(inTarget);
        assertThat(jdbc.queryForObject("select gym_id from active_workout where id = ?", UUID.class, workout)).isEqualTo(target);
        // Geräte: gleicher Datensatz = ein Gerät mit der höheren Anzahl, das andere zieht um
        JsonNode equipment = read(perform(member, get("/api/gyms/" + target + "/equipment"), null).andExpect(status().isOk()));
        assertThat(item(equipment, inTarget).get("quantity").asInt()).isEqualTo(3);
        assertThat(item(equipment, onlySource)).isNotNull();
        assertThat(jdbc.queryForObject("select status from gym_equipment where id = ?", String.class, inSource)).isEqualTo("removed");
        // Verlauf und Meldungen gehören zum Ziel, die Meldung „Dublette“ ist erledigt
        List<String> kinds = new ArrayList<>();
        read(perform(member, get("/api/gyms/" + target + "/changes?size=100"), null)).get("items").forEach(node -> kinds.add(node.get("kind").asString()));
        assertThat(kinds.getFirst()).isEqualTo("gym-merged");
        assertThat(kinds.stream().filter("gym-created"::equals).count()).isEqualTo(2);
        assertThat(jdbc.queryForObject("select resolution from gym_abuse_report where id = ?", String.class, report)).isEqualTo("merged");
        // Ausführbarkeit des Ziels ist fällig
        assertThat(jdbc.queryForObject("select due_at is not null from gym_executability where gym_id = ?", Boolean.class, target)).isTrue();
        assertThat(audit("gym.merge", source)).isOne();

        // Ein zweites Mal geht nicht, und ein Gym nicht in sich selbst
        perform(admin(admin), post("/api/admin/gyms/" + source + "/merge"), Map.of("targetId", target)).andExpect(status().isConflict());
        perform(admin(admin), post("/api/admin/gyms/" + target + "/merge"), Map.of("targetId", target)).andExpect(status().isConflict());
    }

    @Test
    void anomaliesAppearInTheModerationButHomegymsNever() throws Exception {
        TestUser member = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID gym = gym(member, "Auffällig " + token);
        UUID review = UUID.randomUUID();
        jdbc.update(
            "insert into gym_review_item (id, created_at, kind, gym_id, subject_id, detail, status) values (?, now(), 'many_removals', ?, ?, cast('{\"count\": 12}' as jsonb), 'open')",
            review,
            gym,
            member.ownerId()
        );
        UUID home = homegym(member.ownerId(), "Keller " + token);
        UUID homeReview = UUID.randomUUID();
        jdbc.update("insert into gym_review_item (id, created_at, kind, gym_id, status) values (?, now(), 'bulk_change', ?, 'open')", homeReview, home);
        UUID homeReport = UUID.randomUUID();
        jdbc.update(
            "insert into gym_abuse_report (id, created_at, updated_at, gym_id, reason, status) values (?, now(), now(), ?, 'other', 'open')",
            homeReport,
            home
        );

        String raw = perform(admin(admin), get("/api/admin/gyms/moderation"), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode queue = json.readTree(raw);
        JsonNode anomaly = find(queue.get("anomalies"), review);
        assertThat(anomaly.get("kind").asString()).isEqualTo("many_removals");
        assertThat(anomaly.get("detail").get("count").asInt()).isEqualTo(12);
        assertThat(anomaly.get("subject").get("pseudonym").asString()).startsWith("P-");
        assertThat(raw).doesNotContain(home.toString()).doesNotContain(member.ownerId().toString());
        perform(admin(admin), get("/api/admin/overview"), null).andExpect(status().isOk()).andExpect(jsonPath("$.areas[?(@.key == 'moderation')]").exists());

        perform(admin(admin), post("/api/admin/gyms/anomalies/" + review + "/close"), Map.of("dismissed", true)).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select status from gym_review_item where id = ?", String.class, review)).isEqualTo("dismissed");
        perform(admin(admin), post("/api/admin/gyms/anomalies/" + review + "/close"), null).andExpect(status().isConflict());
        perform(admin(admin), post("/api/admin/gyms/anomalies/" + homeReview + "/close"), null).andExpect(status().isNotFound());
        perform(admin(admin), post("/api/admin/gyms/reports/" + homeReport + "/keep"), null).andExpect(status().isNotFound());
        perform(admin(admin), post("/api/admin/gyms/" + home + "/block"), Map.of("blocked", true)).andExpect(status().isNotFound());
    }

    @Test
    void newEquipmentIsInTheReviewListAndApprovingCorrectingAndMergingWorkEverywhere() throws Exception {
        TestUser member = newUser();
        TestUser admin = newUser();
        String token = token();
        UUID gym = gym(member, "Studio " + token);
        UUID other = gym(member, "Studio Süd " + token);
        Map<String, Object> first = new LinkedHashMap<>();
        first.put("name", "Kabelzug doppelt " + token);
        first.put("typeId", "eq-cable");
        first.put("manufacturerText", "Gymco " + token);
        first.put("weightKind", "stack");
        first.put("weightMin", 5);
        first.put("weightMax", 100);
        first.put("exerciseIds", List.of(ROW));
        UUID original = id(read(perform(member, post("/api/equipment-models"), first).andExpect(status().isCreated())).get("model"));
        first.put("name", "Kabelzug Doppel " + token);
        first.put("weightMax", 80);
        first.put("exerciseIds", List.of(ADDUCTOR));
        UUID duplicate = id(read(perform(member, post("/api/equipment-models"), first).andExpect(status().isCreated())).get("model"));
        UUID inGym = adopt(member, gym, duplicate);
        UUID inOther = adopt(member, other, original);

        JsonNode review = read(perform(admin(admin), get("/api/admin/equipment-models/review"), null).andExpect(status().isOk()));
        JsonNode entry = review.valueStream().filter(node -> node.get("item").get("model").get("id").asString().equals(duplicate.toString())).findFirst().orElseThrow();
        assertThat(entry.get("kind").asString()).isEqualTo("equipment");
        assertThat(entry.get("gym").get("name").asString()).isEqualTo("Studio " + token);
        assertThat(entry.get("similar").get(0).get("id").asString()).isEqualTo(original.toString());
        assertThat(entry.get("similar").get(0).get("rangeDiffers").asBoolean()).isTrue();
        assertThat(entry.toString()).doesNotContain(member.ownerId().toString());

        // Freigeben
        JsonNode approved = read(
            perform(admin(admin), post("/api/admin/equipment-models/" + original + "/approve"), Map.of("version", version(admin, original))).andExpect(status().isOk())
        );
        assertThat(approved.get("reviewStatus").asString()).isEqualTo("reviewed");
        assertThat(item(read(perform(member, get("/api/gyms/" + other + "/equipment"), null)), inOther).get("reviewStatus").asString()).isEqualTo("reviewed");

        // Korrigieren: Übung entfernen (nur Administration) und Bereich ändern wirkt im Gym
        Map<String, Object> correction = new LinkedHashMap<>();
        correction.put("version", version(admin, original));
        correction.put("fields", Map.of("weightMax", 120));
        correction.put("removeExerciseIds", List.of(ROW));
        JsonNode corrected = read(perform(admin(admin), put("/api/admin/equipment-models/" + original), correction).andExpect(status().isOk()));
        assertThat(corrected.get("model").get("exercises")).isEmpty();
        assertThat(item(read(perform(member, get("/api/gyms/" + other + "/equipment"), null)), inOther).get("weightMax").asDouble()).isEqualTo(120);

        // Zusammenführen: Gerät im Gym zeigt auf das Ziel, sein abweichender Höchstwert bleibt
        JsonNode merged = read(
            perform(
                admin(admin),
                post("/api/admin/equipment-models/" + duplicate + "/merge"),
                Map.of("version", version(admin, duplicate), "targetId", original)
            ).andExpect(status().isOk())
        );
        assertThat(merged.get("reassigned").asInt()).isOne();
        assertThat(merged.get("merged").get("reviewStatus").asString()).isEqualTo("merged");
        JsonNode moved = item(read(perform(member, get("/api/gyms/" + gym + "/equipment"), null)), inGym);
        assertThat(moved.get("modelId").asString()).isEqualTo(original.toString());
        assertThat(moved.get("weightMax").asDouble()).isEqualTo(80);
        assertThat(merged.get("target").get("model").get("exercises").toString()).as("Übungen des Datensatzes gehen mit").contains(ADDUCTOR.toString());
        JsonNode search = read(perform(member, get("/api/equipment-models?q=" + token), null).andExpect(status().isOk()));
        assertThat(search.toString()).doesNotContain(duplicate.toString());
        // Offline vorbereitete Ergänzung am zusammengeführten Datensatz landet am Ziel
        JsonNode redirected = read(perform(member, patch("/api/equipment-models/" + duplicate), Map.of("manufacturerText", "Neu " + token)).andExpect(status().isOk()));
        assertThat(redirected.get("model").get("id").asString()).isEqualTo(original.toString());
        assertThat(jdbc.queryForObject("select manufacturer_text from equipment_model where id = ?", String.class, original)).isEqualTo("Neu " + token);

        // Verwerfen nur ohne Verwendung
        perform(admin(admin), post("/api/admin/equipment-models/" + original + "/discard"), Map.of("version", version(admin, original)))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.equipment.modelInUse"));
        UUID unused = model(member, "Unbenutzt " + token, ROW);
        perform(admin(admin), post("/api/admin/equipment-models/" + unused + "/discard"), Map.of("version", version(admin, unused))).andExpect(status().isOk());
        assertThat(read(perform(member, get("/api/equipment-models?q=Unbenutzt " + token), null)).toString()).doesNotContain(unused.toString());
        // Verworfene Datensätze lassen sich weder ergänzen noch in ein Gym übernehmen
        perform(member, patch("/api/equipment-models/" + unused), Map.of("manufacturerText", "X")).andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.equipment.modelNotReviewable"));
        perform(member, post("/api/gyms/" + gym + "/equipment"), Map.of("modelId", unused)).andExpect(status().isConflict());
        assertThat(audit("equipment-model.merge", duplicate)).isOne();
    }

    @Test
    void equipmentTypesCanBeMaintainedAndReachTheMembers() throws Exception {
        TestUser member = newUser();
        TestUser admin = newUser();
        JsonNode types = read(perform(admin(admin), get("/api/admin/equipment-types"), null).andExpect(status().isOk()));
        JsonNode cable = types.valueStream().filter(node -> node.get("id").asString().equals("eq-cable")).findFirst().orElseThrow();
        assertThat(cable.get("libraryEquipment").toString()).contains("cable");
        Map<String, Object> change = new LinkedHashMap<>();
        change.put("version", cable.get("version").asLong());
        change.put("libraryEquipment", List.of("cable", "band"));
        change.put("weightKind", "stack");
        change.put("weightMin", 2.5);
        change.put("weightMax", 90);
        change.put("weightStep", 2.5);
        try {
            JsonNode changed = read(perform(admin(admin), put("/api/admin/equipment-types/eq-cable"), change).andExpect(status().isOk()));
            assertThat(changed.get("weightMax").asDouble()).isEqualTo(90);
            JsonNode forMembers = read(perform(member, get("/api/equipment-types"), null).andExpect(status().isOk()));
            assertThat(forMembers.toString()).contains("\"band\"");
            // Veralteter Stand und unbekannte Werte
            perform(admin(admin), put("/api/admin/equipment-types/eq-cable"), change).andExpect(status().isConflict());
            change.put("version", changed.get("version").asLong());
            change.put("libraryEquipment", List.of("laser"));
            perform(admin(admin), put("/api/admin/equipment-types/eq-cable"), change).andExpect(status().isBadRequest());
        } finally {
            jdbc.update("update equipment_type set library_equipment = 'cable', weight_kind = 'stack', weight_min = null, weight_max = null, weight_step = null where id = 'eq-cable'");
        }
    }

    @Test
    void theOwnContributionIsOnlyForThePersonItself() throws Exception {
        TestUser member = newUser();
        TestUser other = newUser();
        String token = token();
        UUID gym = gym(member, "Mitwirkung " + token);
        UUID item = device(member, gym, "Hantelbank " + token, ROW);
        perform(member, patch("/api/gym-equipment/" + item), Map.of("quantity", 2)).andExpect(status().isOk());
        JsonNode own = read(perform(member, get("/api/account/gym-contribution"), null).andExpect(status().isOk()));
        assertThat(own.get("maintained").asLong()).isOne();
        assertThat(own.get("confirmed").asLong()).isOne();
        JsonNode foreign = read(perform(other, get("/api/account/gym-contribution"), null).andExpect(status().isOk()));
        assertThat(foreign.get("maintained").asLong()).isZero();
        mockMvc.perform(get("/api/account/gym-contribution")).andExpect(status().isUnauthorized());
    }

    @Test
    void withoutTheAdminRoleEveryEndpointIsForbidden() throws Exception {
        TestUser member = newUser();
        UUID any = UUID.randomUUID();
        List<MockHttpServletRequestBuilder> requests = List.of(
            get("/api/admin/gyms/moderation"),
            get("/api/admin/gyms"),
            get("/api/admin/gyms/bans"),
            post("/api/admin/gyms/bans"),
            post("/api/admin/gyms/bans/" + any + "/lift"),
            post("/api/admin/gyms/reports/" + any + "/revert"),
            post("/api/admin/gyms/reports/" + any + "/keep"),
            post("/api/admin/gyms/anomalies/" + any + "/close"),
            post("/api/admin/gyms/" + any + "/block"),
            post("/api/admin/gyms/" + any + "/merge"),
            get("/api/admin/equipment-models/review"),
            get("/api/admin/equipment-models"),
            put("/api/admin/equipment-models/" + any),
            post("/api/admin/equipment-models/" + any + "/approve"),
            post("/api/admin/equipment-models/" + any + "/merge"),
            post("/api/admin/equipment-models/" + any + "/discard"),
            get("/api/admin/equipment-types"),
            put("/api/admin/equipment-types/eq-cable")
        );
        for (MockHttpServletRequestBuilder request : requests) {
            perform(member, request, Map.of()).andExpect(status().isForbidden());
        }
    }

    // --- Hilfen ---

    private final java.util.Set<String> admins = java.util.concurrent.ConcurrentHashMap.newKeySet();

    /** Dieselbe Testperson, angemeldet mit der Rolle Administrator ({@link #perform}). */
    private TestUser admin(TestUser user) {
        admins.add(user.subject());
        return user;
    }

    private RequestPostProcessor login(TestUser user) {
        if (!admins.contains(user.subject())) {
            return user.login();
        }
        return oidcLogin()
            .idToken(token -> token.subject(user.subject()).claim("preferred_username", "test-" + user.subject()))
            .authorities(new SimpleGrantedAuthority(AuthoritiesConstants.USER), new SimpleGrantedAuthority(AuthoritiesConstants.ADMIN));
    }

    private UUID latestChange(UUID gym) {
        return jdbc.queryForObject("select id from gym_change_log where gym_id = ? order by changed_at desc, id desc limit 1", UUID.class, gym);
    }

    private long audit(String action, UUID target) {
        Long count = jdbc.queryForObject("select count(*) from admin_audit_event where action = ? and target_id = ?", Long.class, action, target);
        return count == null ? 0 : count;
    }

    private int changesToday(TestUser user) {
        Integer count = jdbc.query(
            "select changes from gym_contribution_count where owner_id = ? and day = current_date",
            rs -> rs.next() ? rs.getInt(1) : 0,
            user.ownerId()
        );
        return count == null ? 0 : count;
    }

    private int quantity(TestUser user, UUID gym, UUID item) throws Exception {
        return item(read(perform(user, get("/api/gyms/" + gym + "/equipment"), null)), item).get("quantity").asInt();
    }

    private long version(TestUser admin, UUID model) throws Exception {
        return read(perform(admin(admin), get("/api/admin/equipment-models/" + model), null).andExpect(status().isOk())).get("version").asLong();
    }

    private UUID reportChange(TestUser reporter, UUID gym, UUID change, String reason) throws Exception {
        return id(read(perform(reporter, post("/api/gyms/" + gym + "/abuse-reports"), Map.of("reason", reason, "changeId", change)).andExpect(status().isCreated())));
    }

    private UUID reportGym(TestUser reporter, UUID gym, String reason) throws Exception {
        return id(read(perform(reporter, post("/api/gyms/" + gym + "/abuse-reports"), Map.of("reason", reason)).andExpect(status().isCreated())));
    }

    private UUID homegym(UUID owner, String name) {
        UUID id = UUID.randomUUID();
        jdbc.update(
            """
            insert into gym (id, version, created_at, updated_at, name, time_zone, kind, home_owner_id, search_name, search_city, search_text)
            values (?, 0, now(), now(), ?, 'Europe/Berlin', 'home', ?, ?, '', ?)""",
            id,
            name,
            owner,
            app.gymprint.gym.domain.GymSearchText.normalize(name),
            app.gymprint.gym.domain.GymSearchText.normalize(name)
        );
        return id;
    }

    private static String token() {
        StringBuilder token = new StringBuilder();
        for (int i = 0; i < 8; i++) {
            token.append((char) ('a' + ThreadLocalRandom.current().nextInt(26)));
        }
        return token.toString();
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", name + " Stadt");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return id(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())));
    }

    private UUID model(TestUser user, String name, UUID exercise) throws Exception {
        Map<String, Object> model = new LinkedHashMap<>();
        model.put("name", name);
        model.put("typeId", "eq-machine");
        model.put("exerciseIds", List.of(exercise));
        return id(read(perform(user, post("/api/equipment-models"), model).andExpect(status().isCreated())).get("model"));
    }

    private UUID adopt(TestUser user, UUID gym, UUID model) throws Exception {
        return id(read(perform(user, post("/api/gyms/" + gym + "/equipment"), Map.of("modelId", model)).andExpect(status().isCreated())));
    }

    private UUID device(TestUser user, UUID gym, String name, UUID exercise) throws Exception {
        return adopt(user, gym, model(user, name, exercise));
    }

    private static JsonNode item(JsonNode list, UUID id) {
        for (JsonNode area : list.get("areas")) {
            for (JsonNode item : area.get("items")) {
                if (item.get("id").asString().equals(id.toString())) {
                    return item;
                }
            }
        }
        throw new AssertionError("Gerät fehlt: " + id);
    }

    private static JsonNode find(JsonNode list, UUID id) {
        return list.valueStream().filter(node -> node.get("id").asString().equals(id.toString())).findFirst().orElseThrow(() -> new AssertionError("fehlt: " + id));
    }

    private static List<String> ids(JsonNode list) {
        return list.valueStream().map(node -> node.get("id").asString()).toList();
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(login(user)).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private static UUID id(JsonNode node) {
        return UUID.fromString(node.get("id").asString());
    }
}

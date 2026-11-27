package app.gymprint.nutrition;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataDocument;
import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.nutrition.domain.FoodEntry;
import app.gymprint.nutrition.domain.GoalValues;
import app.gymprint.nutrition.domain.NutritionDay;
import app.gymprint.nutrition.repository.FoodEntryRepository;
import app.gymprint.nutrition.repository.NutritionDayRepository;
import app.gymprint.nutrition.service.FoodEntrySyncHandler;
import app.gymprint.nutrition.service.NutritionDaySyncHandler;
import app.gymprint.nutrition.service.NutritionGoalsSyncHandler;
import app.gymprint.nutrition.service.NutritionIds;
import app.gymprint.sync.service.SyncFeedService;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #93 auf dem Server: Tage, Einträge, Wasser als Zähler, Ziele und Statistik. */
class NutritionIT extends AbstractRepositoryIT {

    private static final ZoneId BERLIN = ZoneId.of("Europe/Berlin");

    @Autowired
    private JsonMapper json;

    @Autowired
    private NutritionDayRepository days;

    @Autowired
    private FoodEntryRepository entries;

    @Autowired
    private UserProfileService profiles;

    @Autowired
    private SyncFeedService feed;

    @Autowired
    private UserDataRegistry registry;

    @Test
    void twoDevicesAddingWaterOfflineEndUpWithTheSum() throws Exception {
        TestUser user = newUser();
        LocalDate date = LocalDate.of(2026, 11, 27);
        UUID id = NutritionIds.day(user.ownerId(), date);

        // Beide Geräte legen offline denselben Tag mit je +250 ml an (gleiche abgeleitete ID, eigene Schlüssel)
        Map<String, Object> first = op(NutritionDaySyncHandler.ENTITY, id, "CREATE", Map.of("date", "2026-11-27", "waterDeltaMl", 250), Instant.now());
        JsonNode a = pushOne(user, first);
        JsonNode b = pushOne(user, op(NutritionDaySyncHandler.ENTITY, id, "CREATE", Map.of("date", "2026-11-27", "waterDeltaMl", 250), Instant.now().minusSeconds(60)));
        assertThat(a.get("status").asString()).isEqualTo("APPLIED");
        assertThat(b.get("server").get("waterMl").asInt()).isEqualTo(500);
        // Dieselbe Operation erneut (verlorene Quittung) zählt nicht doppelt
        assertThat(pushOne(user, first).get("server").get("waterMl").asInt()).isEqualTo(250);
        assertThat(days.findByIdAndOwnerId(id, user.ownerId()).orElseThrow().getWaterMl()).isEqualTo(500);

        // Über das Ziel hinaus, Rückgängig, nie unter 0
        pushOne(user, op(NutritionDaySyncHandler.ENTITY, id, "UPDATE", Map.of("waterDeltaMl", 3000), Instant.now()));
        assertThat(days.findByIdAndOwnerId(id, user.ownerId()).orElseThrow().getWaterMl()).isEqualTo(3500);
        pushOne(user, op(NutritionDaySyncHandler.ENTITY, id, "UPDATE", Map.of("waterDeltaMl", -5000), Instant.now()));
        NutritionDay day = days.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(day.getWaterMl()).isZero();
        // Momentaufnahme der Ziele beim Anlegen (Startwerte)
        assertThat(day.goals()).isEqualTo(GoalValues.DEFAULTS);

        // Andere Geräte erfahren den Stand über die Änderungsfolge
        assertThat(feed.changes(user.ownerId(), 0, null).changes()).extracting(SyncFeedService.ChangeDto::entity).contains(NutritionDaySyncHandler.ENTITY);
    }

    @Test
    void daysRejectWrongIdsChangedDatesDeletesAndForeignUsers() throws Exception {
        TestUser owner = newUser();
        TestUser other = newUser();
        UUID id = NutritionIds.day(owner.ownerId(), LocalDate.of(2026, 11, 27));
        pushOne(owner, op(NutritionDaySyncHandler.ENTITY, id, "CREATE", Map.of("date", "2026-11-27", "waterDeltaMl", 250), Instant.now()));

        assertThat(errorKey(pushOne(owner, op(NutritionDaySyncHandler.ENTITY, UUID.randomUUID(), "CREATE", Map.of("date", "2026-11-27", "waterDeltaMl", 250), Instant.now())))).isEqualTo("error.notFound");
        assertThat(errorKey(pushOne(other, op(NutritionDaySyncHandler.ENTITY, id, "UPDATE", Map.of("waterDeltaMl", 250), Instant.now())))).isEqualTo("error.notFound");
        assertThat(errorKey(pushOne(other, op(NutritionDaySyncHandler.ENTITY, id, "CREATE", Map.of("date", "2026-11-27", "waterDeltaMl", 250), Instant.now())))).isEqualTo("error.notFound");
        assertThat(errorKey(pushOne(owner, op(NutritionDaySyncHandler.ENTITY, id, "UPDATE", Map.of("date", "2026-11-28"), Instant.now())))).isEqualTo("error.validation");
        assertThat(errorKey(pushOne(owner, op(NutritionDaySyncHandler.ENTITY, id, "UPDATE", Map.of("waterDeltaMl", 20_000), Instant.now())))).isEqualTo("error.validation");
        assertThat(errorKey(pushOne(owner, op(NutritionDaySyncHandler.ENTITY, id, "UPDATE", Map.of("waterMl", 5), Instant.now())))).isEqualTo("error.sync.unknownField");
        assertThat(pushOne(owner, op(NutritionDaySyncHandler.ENTITY, id, "DELETE", null, Instant.now())).get("status").asString()).isEqualTo("REJECTED");
        assertThat(days.findByIdAndOwnerId(id, owner.ownerId()).orElseThrow().getWaterMl()).isEqualTo(250);
    }

    @Test
    void entriesAreMergedLatestWinsAndCreateTheirDay() throws Exception {
        TestUser user = newUser();
        UUID id = UUID.randomUUID();
        Instant t0 = Instant.now().minus(1, ChronoUnit.HOURS);
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("date", "2026-11-27");
        fields.put("name", "  Haferflocken, Quark ");
        fields.put("kcal", 520);
        fields.put("proteinG", 32.25);
        fields.put("carbsG", 60);
        fields.put("fatG", null);
        fields.put("meal", "breakfast");
        fields.put("eatenAt", "2026-11-26T23:10:00Z");
        fields.put("favorite", false);
        JsonNode created = pushOne(user, op(FoodEntrySyncHandler.ENTITY, id, "CREATE", fields, t0));
        assertThat(created.get("status").asString()).isEqualTo("APPLIED");
        assertThat(created.get("server").get("name").asString()).isEqualTo("Haferflocken, Quark");
        assertThat(created.get("server").get("proteinG").asDouble()).isEqualTo(32.3);

        // Kurz nach Mitternacht in Berlin: Das Datum des Geräts zählt, nicht das UTC-Datum des Zeitpunkts
        FoodEntry stored = entries.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(stored.getDate()).isEqualTo(LocalDate.of(2026, 11, 27));
        assertThat(stored.getNutritionDayId()).isEqualTo(NutritionIds.day(user.ownerId(), LocalDate.of(2026, 11, 27)));
        assertThat(days.findByOwnerIdAndDate(user.ownerId(), LocalDate.of(2026, 11, 27))).isPresent();

        // Zwei Geräte: Das neuere Feld gewinnt, das ältere wird verworfen
        pushOne(user, op(FoodEntrySyncHandler.ENTITY, id, "UPDATE", Map.of("kcal", 540, "favorite", true), t0.plusSeconds(60)));
        JsonNode older = pushOne(user, op(FoodEntrySyncHandler.ENTITY, id, "UPDATE", Map.of("kcal", 500, "meal", "snack"), t0.plusSeconds(30)));
        assertThat(older.get("discardedFields")).extracting(JsonNode::asString).containsExactly("kcal");
        stored = entries.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(stored.getKcal()).isEqualTo(540);
        assertThat(stored.isFavorite()).isTrue();
        assertThat(stored.getMeal().wire()).isEqualTo("snack");
        assertThat(stored.getProteinG()).isEqualByComparingTo(new BigDecimal("32.3"));

        // Datum ändern verschiebt den Eintrag auf den anderen Tag
        pushOne(user, op(FoodEntrySyncHandler.ENTITY, id, "UPDATE", Map.of("date", "2026-11-26"), Instant.now()));
        assertThat(entries.findByIdAndOwnerId(id, user.ownerId()).orElseThrow().getNutritionDayId()).isEqualTo(NutritionIds.day(user.ownerId(), LocalDate.of(2026, 11, 26)));

        // Fremde Person: 404; ungültige Werte: 400; Löschen gewinnt
        TestUser other = newUser();
        assertThat(errorKey(pushOne(other, op(FoodEntrySyncHandler.ENTITY, id, "UPDATE", Map.of("kcal", 1), Instant.now())))).isEqualTo("error.notFound");
        assertThat(errorKey(pushOne(other, op(FoodEntrySyncHandler.ENTITY, id, "DELETE", null, Instant.now())))).isEqualTo("error.notFound");
        for (Map<String, Object> patch : List.<Map<String, Object>>of(
            Map.of("name", " "),
            Map.of("name", "x".repeat(81)),
            Map.of("kcal", -1),
            Map.of("kcal", 10_001),
            Map.of("kcal", 1.5),
            Map.of("proteinG", 1000.1),
            Map.of("meal", "brunch"),
            Map.of("date", "2026-13-01"),
            Map.of("favorite", "yes")
        )) {
            assertThat(errorKey(pushOne(user, op(FoodEntrySyncHandler.ENTITY, id, "UPDATE", patch, Instant.now())))).as(patch.toString()).isEqualTo("error.validation");
        }
        assertThat(errorKey(pushOne(user, op(FoodEntrySyncHandler.ENTITY, UUID.randomUUID(), "CREATE", Map.of("name", "Ohne Datum", "kcal", 1, "meal", "snack"), Instant.now())))).isEqualTo("error.validation");
        pushOne(user, op(FoodEntrySyncHandler.ENTITY, id, "DELETE", null, Instant.now()));
        assertThat(entries.findByIdAndOwnerId(id, user.ownerId())).isEmpty();
        assertThat(pushOne(user, op(FoodEntrySyncHandler.ENTITY, id, "UPDATE", Map.of("kcal", 5), Instant.now())).get("status").asString()).isEqualTo("DISCARDED");
    }

    @Test
    void goalsApplyFromTodayAndPastDaysKeepTheirSnapshot() throws Exception {
        TestUser user = newUser();
        profiles.changeTimeZone(user.ownerId(), BERLIN);
        LocalDate today = Instant.now().atZone(BERLIN).toLocalDate();
        LocalDate yesterday = today.minusDays(1);
        pushOne(user, op(NutritionDaySyncHandler.ENTITY, NutritionIds.day(user.ownerId(), yesterday), "CREATE", Map.of("date", yesterday.toString(), "waterDeltaMl", 500), Instant.now()));
        pushOne(user, op(FoodEntrySyncHandler.ENTITY, UUID.randomUUID(), "CREATE", entry(today, "Reis", 780, 40), Instant.now()));
        pushOne(user, op(FoodEntrySyncHandler.ENTITY, UUID.randomUUID(), "CREATE", entry(yesterday, "Lachs", 640, 42), Instant.now()));

        // Die ID der Ziele ist die Profil-ID; fehlende Felder behalten die Startwerte
        assertThat(errorKey(pushOne(user, op(NutritionGoalsSyncHandler.ENTITY, UUID.randomUUID(), "CREATE", Map.of("kcal", 2400), Instant.now())))).isEqualTo("error.notFound");
        assertThat(errorKey(pushOne(user, op(NutritionGoalsSyncHandler.ENTITY, user.ownerId(), "CREATE", Map.of("kcal", 100), Instant.now())))).isEqualTo("error.validation");
        JsonNode goals = pushOne(user, op(NutritionGoalsSyncHandler.ENTITY, user.ownerId(), "CREATE", Map.of("kcal", 2400, "proteinG", 160), Instant.now()));
        assertThat(goals.get("server").get("kcal").asInt()).isEqualTo(2400);
        assertThat(goals.get("server").get("waterMl").asInt()).isEqualTo(3000);
        assertThat(errorKey(pushOne(user, op(NutritionGoalsSyncHandler.ENTITY, user.ownerId(), "DELETE", null, Instant.now())))).isEqualTo("error.sync.operationNotAllowed");

        assertThat(days.findByOwnerIdAndDate(user.ownerId(), today).orElseThrow().goals()).isEqualTo(new GoalValues(2400, 160, 280, 75, 3000));
        assertThat(days.findByOwnerIdAndDate(user.ownerId(), yesterday).orElseThrow().goals()).isEqualTo(GoalValues.DEFAULTS);

        // Statistik: je Tag gegen das damals gültige Ziel
        JsonNode stats = getJson(user, "/api/statistics/nutrition?period=4w");
        assertThat(stats.get("goals").get("kcal").asInt()).isEqualTo(2400);
        assertThat(stats.get("days")).hasSize(2);
        JsonNode past = stats.get("days").get(0);
        assertThat(past.get("date").asString()).isEqualTo(yesterday.toString());
        assertThat(past.get("kcal").asInt()).isEqualTo(640);
        assertThat(past.get("proteinG").asDouble()).isEqualTo(42.0);
        assertThat(past.get("waterMl").asInt()).isEqualTo(500);
        assertThat(past.get("goals").get("kcal").asInt()).isEqualTo(2500);
        assertThat(stats.get("days").get(1).get("goals").get("kcal").asInt()).isEqualTo(2400);
    }

    @Test
    void exportImportCountAndDelete() throws Exception {
        TestUser source = newUser();
        LocalDate date = LocalDate.of(2026, 11, 20);
        pushOne(source, op(NutritionGoalsSyncHandler.ENTITY, source.ownerId(), "CREATE", Map.of("kcal", 2200), Instant.now()));
        pushOne(source, op(NutritionDaySyncHandler.ENTITY, NutritionIds.day(source.ownerId(), date), "CREATE", Map.of("date", date.toString(), "waterDeltaMl", 750), Instant.now()));
        UUID entryId = UUID.randomUUID();
        pushOne(source, op(FoodEntrySyncHandler.ENTITY, entryId, "CREATE", entry(date, "Quark", 150, 20), Instant.now()));

        UserDataDocument export = registry.export(source.ownerId());
        TestUser target = newUser();
        assertThat(section(registry.importData(target.ownerId(), export, ImportMode.PREVIEW)).totals()).isEqualTo(new ImportResult("nutrition", 3, 0, 0));
        registry.importData(target.ownerId(), export, ImportMode.APPLY);
        assertThat(days.findByOwnerIdAndDate(target.ownerId(), date).orElseThrow().getWaterMl()).isEqualTo(750);
        // Die fremde ID des Eintrags wird ersetzt
        assertThat(entries.findAllByOwnerIdOrderByDateAscIdAsc(target.ownerId())).singleElement().satisfies(entry -> {
            assertThat(entry.getId()).isNotEqualTo(entryId);
            assertThat(entry.getName()).isEqualTo("Quark");
        });
        // Erneuter Import in dasselbe Konto: Ziele und Tag schon da, Eintrag mit eigener ID schon da
        assertThat(section(registry.importData(source.ownerId(), export, ImportMode.APPLY)).totals()).isEqualTo(new ImportResult("nutrition", 0, 3, 0));
        assertThat(registry.count(source.ownerId())).containsEntry("nutrition", 3L);
        registry.deleteAll(source.ownerId());
        assertThat(registry.count(source.ownerId())).containsEntry("nutrition", 0L);
    }

    @Test
    void statisticsOfAnotherPersonStayHidden() throws Exception {
        TestUser owner = newUser();
        pushOne(owner, op(FoodEntrySyncHandler.ENTITY, UUID.randomUUID(), "CREATE", entry(Instant.now().atZone(BERLIN).toLocalDate(), "Reis", 500, 10), Instant.now()));
        TestUser other = newUser();
        assertThat(getJson(other, "/api/statistics/nutrition?period=4w").get("days")).isEmpty();
    }

    private static Map<String, Object> entry(LocalDate date, String name, int kcal, double protein) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("date", date.toString());
        fields.put("name", name);
        fields.put("kcal", kcal);
        fields.put("proteinG", protein);
        fields.put("meal", "lunch");
        fields.put("eatenAt", Instant.now().toString());
        return fields;
    }

    private static ImportResult section(List<ImportResult> results) {
        return results.stream().filter(result -> result.section().equals("nutrition")).findFirst().orElseThrow();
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

    private JsonNode pushOne(TestUser user, Map<String, Object> operation) throws Exception {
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

    private JsonNode getJson(TestUser user, String path) throws Exception {
        return json.readTree(mockMvc.perform(get(path).with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}

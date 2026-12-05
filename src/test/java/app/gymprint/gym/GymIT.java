package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.account.data.UserDataRegistry;
import app.gymprint.gym.domain.GymContributionBan;
import app.gymprint.gym.domain.Provider;
import app.gymprint.gym.repository.GymContributionBanRepository;
import app.gymprint.gym.repository.ProviderRepository;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestUser;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Akzeptanzkriterien aus #80: Gyms als gemeinsame Daten mit Suche, Sichtbarkeit, Dublettenprüfung, Umkreis, festem Gym,
 * Favoriten, Schreibschutz und Anlegen über die Warteschlange. Jeder Test arbeitet mit eigenen Namen, Orten und
 * Koordinaten, damit sich die Tests (ohne Zurückrollen) nicht gegenseitig als Dubletten oder Nachbarn sehen.
 */
@ExtendWith(OutputCaptureExtension.class)
class GymIT extends AbstractRepositoryIT {

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private ProviderRepository providers;

    @Autowired
    private GymContributionBanRepository bans;

    @Autowired
    private UserDataRegistry registry;

    @Test
    void aNewPublicGymIsFoundByOthersAndSurvivesTheDeletionOfItsCreator() throws Exception {
        TestUser creator = newUser();
        TestUser other = newUser();
        String token = token();
        String city = "Stadt " + token;

        JsonNode created = createGym(creator, gym("Kraftwerk " + token, city, "DE"));
        UUID id = UUID.fromString(created.get("id").asString());
        assertThat(created.get("kind").asString()).isEqualTo("public");
        assertThat(created.get("timeZone").asString()).isEqualTo("Europe/Berlin");
        assertThat(created.has("createdBy")).as("angelegt von bleibt intern").isFalse();

        JsonNode found = search(other, "q=kraftwerk+" + token);
        assertThat(ids(found.get("items"))).containsExactly(id);
        assertThat(jdbc.queryForObject("select created_by from gym where id = ?", UUID.class, id)).isEqualTo(creator.ownerId());

        tx.executeWithoutResult(status -> registry.deleteAll(creator.ownerId()));

        assertThat(jdbc.queryForObject("select count(*) from gym where id = ? and created_by is null", Long.class, id)).isOne();
        assertThat(ids(search(other, "q=kraftwerk+" + token).get("items"))).containsExactly(id);
    }

    @Test
    void theDuplicateCheckFindsOtherSpellingsInTheSameCityAndTheSameNameNearby() throws Exception {
        TestUser first = newUser();
        TestUser second = newUser();
        String token = token();
        double lat = latitude();
        double lon = longitude();
        Map<String, Object> existing = gym("Fitness First Köln Zentrum " + token, "Köln " + token, "DE");
        existing.put("postalCode", "50667");
        UUID cologne = UUID.fromString(createGym(first, existing).get("id").asString());
        Map<String, Object> nearby = gym("Muckibude " + token, "Ort " + token, "DE");
        nearby.put("latitude", lat);
        nearby.put("longitude", lon);
        UUID muckibude = UUID.fromString(createGym(first, nearby).get("id").asString());

        // Andere Schreibweise im selben Ort
        Map<String, Object> spelling = gym("FitnessFirst Koeln-Zentrum GmbH " + token, "koeln " + token, "DE");
        JsonNode candidates = duplicateCheck(second, spelling).get("candidates");
        assertThat(ids(candidates, "gym")).containsExactly(cologne);
        assertThat(texts(candidates.get(0).get("reasons"))).containsExactly("similarName", "sameCity");

        // Gleicher Name 200 m entfernt, anderer Ort (z. B. Stadtteil statt Stadt)
        Map<String, Object> sameName = gym("Muckibude " + token, "Vorort " + token, "DE");
        sameName.put("latitude", lat + 0.0018);
        sameName.put("longitude", lon);
        candidates = duplicateCheck(second, sameName).get("candidates");
        assertThat(ids(candidates, "gym")).containsExactly(muckibude);
        assertThat(texts(candidates.get(0).get("reasons"))).containsExactly("similarName", "nearby");
        assertThat(candidates.get(0).get("distanceMeters").asLong()).isBetween(190L, 210L);

        // Anlegen ohne Bestätigung: 409 mit Kandidaten; mit Bestätigung angelegt
        perform(second, post("/api/gyms"), sameName)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.errorKey").value("error.gym.duplicate"))
            .andExpect(jsonPath("$.candidates[0].gym.id").value(muckibude.toString()));
        sameName.put("createDespiteDuplicates", true);
        perform(second, post("/api/gyms"), sameName).andExpect(status().isCreated());

        // Kein Kandidat: anderer Name im selben Ort
        assertThat(duplicateCheck(second, gym("Yoga Loft " + token, "Köln " + token, "DE")).get("candidates").size()).isZero();
    }

    @Test
    void theSearchFindsGymsByNameProviderAndCityButNeverHomegymsOfOthers() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        String token = token();
        UUID provider = provider("Kette " + token);
        Map<String, Object> chain = gym("Studio Nord", "Hafenstadt " + token, "DE");
        chain.put("providerId", provider);
        double lat = latitude();
        double lon = longitude();
        chain.put("latitude", lat);
        chain.put("longitude", lon);
        UUID chainGym = UUID.fromString(createGym(user, chain).get("id").asString());
        UUID single = UUID.fromString(createGym(user, gym("Eisenhalle " + token, "Bergdorf " + token, "AT")).get("id").asString());
        UUID homegym = insertHomegym(other.ownerId(), "Kellergym " + token, "Hafenstadt " + token, lat, lon);

        assertThat(ids(search(user, "q=eisenhalle+" + token).get("items"))).containsExactly(single);
        assertThat(ids(search(user, "q=kette+" + token).get("items"))).as("über den Anbieter").containsExactly(chainGym);
        assertThat(ids(search(user, "q=hafenstadt+" + token).get("items"))).as("über den Ort, ohne fremdes Homegym").containsExactly(chainGym);
        assertThat(ids(search(user, "providerId=" + provider).get("items"))).containsExactly(chainGym);
        assertThat(ids(search(user, "city=hafenstadt+" + token).get("items"))).containsExactly(chainGym);
        assertThat(ids(search(user, "q=kellergym+" + token).get("items"))).isEmpty();
        assertThat(ids(nearby(user, lat, lon, 20.0).get("gyms"), "gym")).containsExactly(chainGym);
        expectNotFoundForOtherUser(get("/api/gyms/{id}", homegym));

        // Die Eigentümerin öffnet ihr Homegym, findet es aber auch selbst nicht in der Suche (#89, FA-GYM-18)
        perform(other, get("/api/gyms/" + homegym), null).andExpect(status().isOk()).andExpect(jsonPath("$.access").value("owner"));
        assertThat(ids(search(other, "q=kellergym+" + token).get("items"))).isEmpty();
        assertThat(ids(nearby(other, lat, lon, 20.0).get("gyms"), "gym")).doesNotContain(homegym);

        // Anbietersuche
        JsonNode found = json.readTree(perform(user, get("/api/providers?q=kette+" + token), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertThat(ids(found.get("items"))).containsExactly(provider);
    }

    @Test
    void blockedGymsStayFindableAndMergedGymsLeadToTheirTarget() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID target = UUID.fromString(createGym(user, gym("Zielstudio " + token, "Zielort " + token, "DE")).get("id").asString());
        UUID merged = UUID.fromString(createGym(user, gym("Altstudio " + token, "Altort " + token, "DE")).get("id").asString());
        UUID blocked = UUID.fromString(createGym(user, gym("Sperrstudio " + token, "Sperrort " + token, "DE")).get("id").asString());
        jdbc.update("update gym set status = 'merged', merged_into_id = ? where id = ?", target, merged);
        jdbc.update("update gym set status = 'blocked' where id = ?", blocked);

        assertThat(ids(search(user, "q=altstudio+" + token).get("items"))).isEmpty();
        JsonNode blockedHit = search(user, "q=sperrstudio+" + token).get("items").get(0);
        assertThat(blockedHit.get("status").asString()).isEqualTo("blocked");
        perform(user, get("/api/gyms/{id}", merged), null).andExpect(status().isOk()).andExpect(jsonPath("$.id").value(target.toString()));
    }

    @Test
    void theNearbyQuerySortsByDistanceAndNeverStoresOrLogsTheLocation(CapturedOutput output) throws Exception {
        TestUser user = newUser();
        String token = token();
        double lat = latitude();
        double lon = longitude();
        UUID far = createAt(user, "Weit " + token, lat + 0.004, lon);
        UUID close = createAt(user, "Nah " + token, lat + 0.001, lon);
        createAt(user, "Draussen " + token, lat + 0.05, lon);
        long gymsBefore = jdbc.queryForObject("select count(*) from gym", Long.class);
        long changesBefore = jdbc.queryForObject("select count(*) from sync_change", Long.class);

        // Standort mit vielen Nachkommastellen; der Server rundet auf drei
        double userLat = lat + 0.000_123_4;
        double userLon = lon + 0.000_043_21;
        JsonNode gyms = nearby(user, userLat, userLon, 25.0).get("gyms");
        assertThat(ids(gyms, "gym")).containsExactly(close, far);
        assertThat(gyms.get(0).get("distanceMeters").asLong()).isLessThan(gyms.get(1).get("distanceMeters").asLong());

        assertThat(jdbc.queryForObject("select count(*) from gym", Long.class)).isEqualTo(gymsBefore);
        assertThat(jdbc.queryForObject("select count(*) from sync_change", Long.class)).isEqualTo(changesBefore);
        assertThat(output.getAll()).doesNotContain(fragment(userLat)).doesNotContain(fragment(userLon)).contains("POST /api/gyms/nearby -> 200");
    }

    @Test
    void homeGymAndProviderExcludeEachOtherAndFavoritesReachTheSecondDevice() throws Exception {
        TestUser user = newUser();
        String token = token();
        UUID provider = provider("Anbieter " + token);
        UUID home = UUID.fromString(createGym(user, gym("Heimstudio " + token, "Heimort " + token, "DE")).get("id").asString());
        UUID favorite = UUID.fromString(createGym(user, gym("Lieblingsstudio " + token, "Lieblingsort " + token, "DE")).get("id").asString());
        Map<String, Object> branch = gym("Filiale " + token, "Filialort " + token, "DE");
        branch.put("providerId", provider);
        UUID branchGym = UUID.fromString(createGym(user, branch).get("id").asString());
        Instant t0 = Instant.now().minusSeconds(600);

        // Gerät B ist bis hierher befüllt
        JsonNode start = json.readTree(perform(user, get("/api/sync/snapshot"), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        long since = start.get("seq").asLong();
        long scopeSince = start.get("scopeSeq").asLong();
        assertThat(start.get("entities").get("gym").size()).as("noch nichts im Umfang").isZero();

        // Gerät A: festes Gym und ein Favorit
        JsonNode applied = push(user, preference(user.ownerId(), "CREATE", Map.of("homeGymId", home, "favorites", List.of(favorite)), t0));
        assertThat(applied.get("status").asString()).isEqualTo("APPLIED");
        // Später der Anbieter: hebt das feste Gym auf
        applied = push(user, preference(user.ownerId(), "UPDATE", Map.of("providerId", provider), t0.plusSeconds(60)));
        assertThat(applied.get("server").get("homeGymId").isNull()).isTrue();
        assertThat(applied.get("server").get("providerId").asString()).isEqualTo(provider.toString());
        // Ein älterer Stand eines dritten Geräts mit festem Gym verliert gegen den Anbieter
        JsonNode older = push(user, preference(user.ownerId(), "UPDATE", Map.of("homeGymId", home), t0.plusSeconds(30)));
        assertThat(texts(older.get("discardedFields"))).containsExactly("homeGymId");
        assertThat(older.get("server").get("providerId").asString()).isEqualTo(provider.toString());
        // Beides zugleich geht nicht
        Map<String, Object> both = new LinkedHashMap<>();
        both.put("homeGymId", home);
        both.put("providerId", provider);
        assertThat(push(user, preference(user.ownerId(), "UPDATE", both, t0.plusSeconds(90))).get("errorKey").asString()).isEqualTo("error.validation");
        // Favorit ergänzen und wieder entfernen
        push(user, preference(user.ownerId(), "UPDATE", Map.of("favorites", List.of(favorite, home)), t0.plusSeconds(120)));
        applied = push(user, preference(user.ownerId(), "UPDATE", Map.of("favorites", List.of(home)), t0.plusSeconds(180)));
        assertThat(texts(applied.get("server").get("favorites"))).containsExactly(home.toString());
        // Unbekanntes Gym als Favorit
        assertThat(push(user, preference(user.ownerId(), "UPDATE", Map.of("favorites", List.of(UUID.randomUUID())), t0.plusSeconds(200))).get("errorKey").asString()).isEqualTo(
            "error.validation"
        );

        // Gerät B sieht den neuen Stand; die Gyms im neuen Umfang haben sich seitdem nicht geändert (es lädt sie einmal)
        JsonNode delta = changes(user, since, scopeSince);
        JsonNode last = delta.get("changes").get(delta.get("changes").size() - 1);
        assertThat(last.get("entity").asString()).isEqualTo("gym-preference");
        assertThat(last.get("data").get("providerId").asString()).isEqualTo(provider.toString());
        assertThat(texts(last.get("data").get("favorites"))).containsExactly(home.toString());
        assertThat(delta.get("scopeChanges").size()).isZero();

        // Erstbefüllung: Vorlieben und gespiegelte Gyms
        JsonNode snapshot = json.readTree(perform(user, get("/api/sync/snapshot"), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertThat(snapshot.get("scopeSeq").asLong()).isPositive();
        assertThat(ids(snapshot.get("entities").get("gym"))).containsExactlyInAnyOrder(branchGym, home);
        assertThat(snapshot.get("entities").get("gym-preference").size()).isOne();

        // Nach einer Änderung des Umfangs lädt das Gerät den Stand der gespiegelten Gyms einmal nach (#82)
        JsonNode mirrored = json.readTree(perform(user, get("/api/gyms/mirror"), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
        assertThat(ids(mirrored.get("gyms"))).containsExactlyInAnyOrder(branchGym, home);
        assertThat(mirrored.get("gyms").get(0).get("updatedAt").asString()).isNotBlank();
        assertThat(ids(json.readTree(perform(newUser(), get("/api/gyms/mirror"), null).andReturn().getResponse().getContentAsString()).get("gyms"))).isEmpty();

        // Eine neue Filiale des Anbieters kommt beim nächsten Abgleich mit
        Map<String, Object> second = gym("Zweite Filiale " + token, "Neuort " + token, "DE");
        second.put("providerId", provider);
        UUID newBranch = UUID.fromString(createGym(newUser(), second).get("id").asString());
        // Dazu kommt ihr Eintrag im Verlauf (gym-change, #88)
        JsonNode scoped = changes(user, delta.get("next").asLong(), delta.get("scopeNext").asLong()).get("scopeChanges");
        List<UUID> gymIds = new ArrayList<>();
        List<String> entities = new ArrayList<>();
        scoped.forEach(change -> {
            entities.add(change.get("entity").asString());
            if ("gym".equals(change.get("entity").asString())) {
                gymIds.add(UUID.fromString(change.get("id").asString()));
            }
        });
        assertThat(gymIds).containsExactly(newBranch);
        assertThat(entities).containsExactlyInAnyOrder("gym", "gym-change");

        // Vorlieben anderer Personen gibt es nicht
        JsonNode foreign = push(newUser(), preference(user.ownerId(), "UPDATE", Map.of("favorites", List.of()), Instant.now()));
        assertThat(foreign.get("errorKey").asString()).isEqualTo("error.notFound");
    }

    @Test
    void theHundredAndFirstChangeOfADayIsRejectedAndABannedPersonCannotWrite() throws Exception {
        TestUser user = newUser();
        String token = token();
        createGym(user, gym("Erstes " + token, "Limitort " + token, "DE"));
        assertThat(jdbc.queryForObject("select changes from gym_contribution_count where owner_id = ?", Integer.class, user.ownerId())).isOne();
        // Bis 100 aufgefüllt; die nächste Änderung ist die 101.
        jdbc.update("update gym_contribution_count set changes = 100 where owner_id = ? and day = ?", user.ownerId(), LocalDate.now(ZoneOffset.UTC));

        perform(user, post("/api/gyms"), gym("Zuviel " + token, "Limitort " + token, "DE"))
            .andExpect(status().isTooManyRequests())
            .andExpect(header().exists("Retry-After"))
            .andExpect(jsonPath("$.errorKey").value("error.gym.dailyLimit"))
            .andExpect(jsonPath("$.reason").value("dailyLimit"));
        JsonNode queued = push(user, community(UUID.randomUUID(), gym("Zuviel offline " + token, "Limitort " + token, "DE")));
        assertThat(queued.get("status").asString()).isEqualTo("REJECTED");
        assertThat(queued.get("errorKey").asString()).isEqualTo("error.gym.dailyLimit");
        assertThat(jdbc.queryForObject("select changes from gym_contribution_count where owner_id = ?", Integer.class, user.ownerId())).isEqualTo(100);

        TestUser banned = newUser();
        tx.executeWithoutResult(status -> bans.save(new GymContributionBan(UUID.randomUUID(), banned.ownerId(), "Spam", null)));
        perform(banned, post("/api/gyms"), gym("Gesperrt " + token, "Bannort " + token, "DE"))
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.errorKey").value("error.gym.banned"));
        // Ein abgelaufener Ausschluss gilt nicht mehr
        TestUser former = newUser();
        tx.executeWithoutResult(status -> bans.save(new GymContributionBan(UUID.randomUUID(), former.ownerId(), null, Instant.now().minusSeconds(60))));
        createGym(former, gym("Wieder dabei " + token, "Bannort " + token, "DE"));
    }

    @Test
    void aGymCreatedOfflineIsTakenOverAndADuplicateBecomesAConflict() throws Exception {
        TestUser user = newUser();
        TestUser other = newUser();
        String token = token();
        UUID id = UUID.randomUUID();
        Map<String, Object> patch = gym("Offline Studio " + token, "Offlineort " + token, "de");
        patch.put("latitude", 51.5);
        patch.put("longitude", 7.4);

        JsonNode applied = push(user, community(id, patch));
        assertThat(applied.get("status").asString()).isEqualTo("APPLIED");
        assertThat(applied.get("server").get("id").asString()).isEqualTo(id.toString());
        assertThat(applied.get("server").get("country").asString()).isEqualTo("DE");
        assertThat(ids(search(other, "q=offline+studio+" + token).get("items"))).containsExactly(id);
        // Dieselbe Operation noch einmal (neuer Schlüssel, Quittung verloren): nichts Neues
        assertThat(push(user, community(id, patch)).get("status").asString()).isEqualTo("APPLIED");

        // Eine andere Person hat dasselbe Gym offline angelegt
        UUID duplicate = UUID.randomUUID();
        JsonNode conflict = push(other, community(duplicate, gym("Offline-Studio " + token, "Offlineort " + token, "DE")));
        assertThat(conflict.get("status").asString()).isEqualTo("CONFLICT");
        assertThat(conflict.get("server").get("id").asString()).isEqualTo(id.toString());
        assertThat(jdbc.queryForObject("select count(*) from gym where id = ?", Long.class, duplicate)).isZero();

        // Andere Operationen auf Gyms gibt es (noch) nicht
        Map<String, Object> create = community(UUID.randomUUID(), gym("Neu " + token, "Ort " + token, "DE"));
        create.put("op", "CREATE");
        assertThat(push(user, create).get("errorKey").asString()).isEqualTo("error.sync.operationNotAllowed");
        Map<String, Object> unknown = gym("Neu " + token, "Ort " + token, "DE");
        unknown.put("createdBy", user.ownerId());
        assertThat(push(user, community(UUID.randomUUID(), unknown)).get("errorKey").asString()).isEqualTo("error.sync.unknownField");
    }

    @Test
    void invalidGymsAreRejected() throws Exception {
        TestUser user = newUser();
        String token = token();
        for (Map<String, Object> body : List.of(
            gym(" ", "Ort " + token, "DE"),
            gym("Studio " + token, null, "DE"),
            gym("Studio " + token, "Ort " + token, "XX"),
            withCoordinates(gym("Studio " + token, "Ort " + token, "DE"), 50.0, null)
        )) {
            perform(user, post("/api/gyms"), body).andExpect(status().isBadRequest());
        }
        Map<String, Object> withProvider = gym("Studio " + token, "Ort " + token, "DE");
        withProvider.put("providerId", UUID.randomUUID());
        perform(user, post("/api/gyms"), withProvider).andExpect(status().isBadRequest()).andExpect(jsonPath("$.errorKey").value("error.gym.providerUnavailable"));
    }

    // --- Helfer ---

    /**
     * Zufälliges Wort nur aus Buchstaben, die in keinem Suchwort dieser Tests vorkommen: Sonst teilt es Trigramme mit
     * ihnen (beginnt es etwa mit „a“, findet „altstudio“ über {@code <%} auch „Zielstudio <token>“), und die Suche
     * trifft zufällig mehr Gyms.
     */
    private static String token() {
        String letters = "bcjqvxz";
        StringBuilder token = new StringBuilder();
        for (int i = 0; i < 10; i++) {
            token.append(letters.charAt(ThreadLocalRandom.current().nextInt(letters.length())));
        }
        return token.toString();
    }

    /** Zufälliger Punkt, weit weg von denen anderer Tests. */
    private static double latitude() {
        return ThreadLocalRandom.current().nextDouble(-60, 60);
    }

    private static double longitude() {
        return ThreadLocalRandom.current().nextDouble(-170, 170);
    }

    /** Ein Teil der Koordinate, der nur im übergebenen Wert vorkommt (die gerundete Fassung ist kürzer). */
    private static String fragment(double coordinate) {
        return String.format(Locale.ROOT, "%.6f", coordinate).substring(0, String.format(Locale.ROOT, "%.6f", coordinate).length() - 1);
    }

    private static Map<String, Object> gym(String name, String city, String country) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", city);
        body.put("country", country);
        return body;
    }

    private static Map<String, Object> withCoordinates(Map<String, Object> body, Double latitude, Double longitude) {
        body.put("latitude", latitude);
        body.put("longitude", longitude);
        return body;
    }

    private UUID createAt(TestUser user, String name, double latitude, double longitude) throws Exception {
        Map<String, Object> body = withCoordinates(gym(name, name + " Ort", "DE"), latitude, longitude);
        return UUID.fromString(createGym(user, body).get("id").asString());
    }

    private UUID provider(String name) {
        UUID id = UUID.randomUUID();
        tx.executeWithoutResult(status -> providers.saveAndFlush(new Provider(id, name)));
        return id;
    }

    private UUID insertHomegym(UUID owner, String name, String city, double latitude, double longitude) {
        UUID id = UUID.randomUUID();
        jdbc.update(
            """
            insert into gym (id, version, created_at, updated_at, name, city, country, latitude, longitude, time_zone, kind, home_owner_id,
              search_name, search_city, search_text)
            values (?, 0, now(), now(), ?, ?, 'DE', ?, ?, 'Europe/Berlin', 'home', ?, ?, ?, ?)""",
            id,
            name,
            city,
            latitude,
            longitude,
            owner,
            app.gymprint.gym.domain.GymSearchText.normalize(name),
            app.gymprint.gym.domain.GymSearchText.normalize(city),
            app.gymprint.gym.domain.GymSearchText.of(name, null, city)
        );
        return id;
    }

    private JsonNode createGym(TestUser user, Map<String, Object> body) throws Exception {
        return json.readTree(perform(user, post("/api/gyms"), body).andExpect(status().isCreated()).andReturn().getResponse().getContentAsString());
    }

    private JsonNode duplicateCheck(TestUser user, Map<String, Object> body) throws Exception {
        return json.readTree(perform(user, post("/api/gyms/duplicate-check"), body).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    private JsonNode search(TestUser user, String query) throws Exception {
        return json.readTree(perform(user, get("/api/gyms?" + query), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    private JsonNode nearby(TestUser user, double latitude, double longitude, Double accuracy) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("latitude", latitude);
        body.put("longitude", longitude);
        body.put("accuracyMeters", accuracy);
        return json.readTree(perform(user, post("/api/gyms/nearby"), body).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    private JsonNode changes(TestUser user, long since, Long scopeSince) throws Exception {
        String url = "/api/sync/changes?since=" + since + (scopeSince == null ? "" : "&scopeSince=" + scopeSince);
        return json.readTree(perform(user, get(url), null).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(user.login()).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private static Map<String, Object> preference(UUID id, String type, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "gym-preference");
        op.put("id", id);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", clientTs);
        return op;
    }

    private static Map<String, Object> community(UUID id, Map<String, Object> patch) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", "gym");
        op.put("id", id);
        op.put("op", "COMMUNITY");
        op.put("patch", patch);
        op.put("clientTs", Instant.now());
        return op;
    }

    private JsonNode push(TestUser user, Map<String, Object> operation) throws Exception {
        String body = perform(user, post("/api/sync/push"), Map.of("operations", List.of(operation)))
            .andExpect(status().isOk())
            .andReturn()
            .getResponse()
            .getContentAsString();
        return json.readTree(body).get("results").get(0);
    }

    private static List<UUID> ids(JsonNode items) {
        return ids(items, null);
    }

    private static List<UUID> ids(JsonNode items, String nested) {
        List<UUID> ids = new ArrayList<>();
        for (JsonNode item : items) {
            JsonNode node = nested == null ? item : item.get(nested);
            ids.add(UUID.fromString(node.get("id").asString()));
        }
        return ids;
    }

    private static List<String> texts(JsonNode array) {
        List<String> texts = new ArrayList<>();
        array.forEach(item -> texts.add(item.asString()));
        return texts;
    }
}

package app.gymprint.gym;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.gym.service.manufacturer.ManufacturerSourceService;
import app.gymprint.security.AuthoritiesConstants;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.MutableClock;
import app.gymprint.test.TestUser;
import io.micrometer.core.instrument.MeterRegistry;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ThreadLocalRandom;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Herstellerabfrage (#133, ADR 0105) mit der Beispieldatei aus #131 und fester Uhr: Probelauf ohne Wirkung, Aktivieren,
 * Anlegen, Ändern, Einstellen, Weitergabe an die Gym-Geräte unter Beachtung abweichender Werte (Abnahmekriterium 13),
 * Prüfpunkte erst nach Freigabe und Pause nach drei Fehlschlägen in Folge.
 */
// Dieselbe Uhr-Konfiguration wie EquipmentReportsIT, damit beide denselben Spring-Kontext teilen
@Import(EquipmentReportsIT.Clocks.class)
class ManufacturerSyncIT extends AbstractRepositoryIT {

    private static final Path SAMPLE = Path.of("docs/hersteller/beispiel/beispielwerk-produktliste.csv");
    private static final String BASE = "/api/admin/manufacturer-sources";
    private static final UUID LEG_PRESS_CALF = Exercise.libraryId("ex-leg-press-calf-raise");

    private final Set<String> admins = ConcurrentHashMap.newKeySet();

    @Autowired
    private MutableClock clock;

    @Autowired
    private JsonMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private ManufacturerSourceService sources;

    @Autowired
    private MeterRegistry meters;

    @AfterEach
    void resetClock() {
        clock.reset();
    }

    /** Abnahmekriterium 13: Nach dem nächsten regulären Lauf zeigen alle Geräte des Modells den neuen Gewichtsbereich, außer bewusst abweichenden Werten. */
    @Test
    void theNextRegularRunPassesNewWeightsToAllEquipmentExceptCustomValues() throws Exception {
        TestUser admin = admin(newUser());
        TestUser member = newUser();
        String token = token();
        UUID source = activeFileSource(admin, token, sample());

        // „Jetzt abfragen“: acht Modelle, die Hüftstrecker-Station ohne bekannten Typ wartet auf die Prüfung
        JsonNode first = read(perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk()));
        assertThat(first.get("status").asString()).isEqualTo("success");
        assertThat(first.get("created").asInt()).isEqualTo(8);
        assertThat(first.get("review").asInt()).isGreaterThanOrEqualTo(1);
        assertThat(jdbc.queryForObject("select count(*) from equipment_model where source_id = ? and origin = 'manufacturer'", Long.class, source)).isEqualTo(8);
        assertThat(jdbc.queryForObject("select catalog_hold from equipment_model where source_id = ? and external_id = 'bw-1008'", Boolean.class, source)).isTrue();
        assertThat(jdbc.queryForObject("select weight_max from equipment_model where source_id = ? and external_id = 'bw-1006'", java.math.BigDecimal.class, source)).isEqualByComparingTo("90.72");
        UUID legPress = model(source, "bw-1001");
        assertThat(jdbc.queryForObject("select device_type_id from equipment_model where id = ?", String.class, legPress)).isEqualTo("eq-leg-press-45");

        // Zwei Gyms nutzen die Beinpresse, eines mit bewusst anderem Höchstgewicht
        UUID custom = id(adopt(member, gym(member, "Herstellerstudio A " + token), legPress, Map.of("weightMax", 300)));
        UUID gymB = gym(member, "Herstellerstudio B " + token);
        UUID plain = id(adopt(member, gymB, legPress, Map.of()));
        UUID gymA = UUID.fromString(jdbc.queryForObject("select gym_id from gym_equipment where id = ?", String.class, custom));

        // Neue Fassung: Beinpresse bis 450 kg, Hantelsatz fehlt; der Probelauf zeigt die Wirkung und ändert nichts
        String changed = sample().replace("plates,0,400,1.25,kg,Rückenlehne", "plates,0,450,2.5,kg,Rückenlehne").replaceAll("(?m)^BW-1005,.*\\R", "");
        JsonNode trial = upload(admin, source, changed, "2026-12-01");
        assertThat(trial.get("trial").asBoolean()).isTrue();
        assertThat(trial.get("updated").asInt()).isEqualTo(1);
        assertThat(trial.get("discontinued").asInt()).isEqualTo(1);
        assertThat(trial.get("preview").get("gyms").asLong()).isEqualTo(2);
        assertThat(trial.get("preview").get("equipment").asLong()).isGreaterThanOrEqualTo(1);
        assertThat(item(equipment(member, gymB), plain).get("weightMax").decimalValue()).isEqualByComparingTo("400");

        // Der reguläre Lauf im Fenster nach Ablauf des Abstands übernimmt die Datei
        clock.advance(Duration.ofDays(8));
        assertThat(sources.scheduledRun()).isGreaterThanOrEqualTo(1);
        JsonNode runs = read(perform(admin, get(BASE + "/" + source + "/runs"), null).andExpect(status().isOk()));
        JsonNode regular = runs.get(0);
        assertThat(regular.get("trigger").asString()).isEqualTo("schedule");
        assertThat(regular.get("updated").asInt()).isEqualTo(1);
        assertThat(regular.get("discontinued").asInt()).isEqualTo(1);

        JsonNode followed = item(equipment(member, gymB), plain);
        assertThat(followed.get("weightMax").decimalValue()).isEqualByComparingTo("450");
        assertThat(followed.get("weightStep").decimalValue()).isEqualByComparingTo("2.5");
        assertThat(followed.get("origin").asString()).isEqualTo("manufacturer");
        assertThat(followed.get("sourceAsOf").asString()).isEqualTo("2026-12-01");
        assertThat(followed.get("sourceId").asString()).isEqualTo(source.toString());
        JsonNode kept = item(equipment(member, gymA), custom);
        assertThat(kept.get("weightMax").decimalValue()).as("bewusst abweichend bleibt").isEqualByComparingTo("300");
        assertThat(kept.get("weightStep").decimalValue()).isEqualByComparingTo("2.5");
        assertThat(jdbc.queryForObject("select status from equipment_model where source_id = ? and external_id = 'bw-1005'", String.class, source)).isEqualTo("discontinued");

        // Verlauf am Gym: Herstellerdaten mit altem und neuem Wert, ohne Person
        JsonNode history = read(perform(member, get("/api/gyms/" + gymB + "/changes"), null).andExpect(status().isOk())).get("items");
        JsonNode entry = first(history, "manufacturer-data");
        assertThat(entry.get("oldValue").get("weightMax").asString()).isEqualTo("400");
        assertThat(entry.get("newValue").get("weightMax").asString()).isEqualTo("450");
        assertThat(entry.get("revertible").asBoolean()).isFalse();

        // Derselbe Stand beim nächsten Lauf: unverändert, ohne neue Einträge
        clock.advance(Duration.ofDays(8));
        sources.scheduledRun();
        assertThat(read(perform(admin, get(BASE + "/" + source + "/runs"), null)).get(0).get("status").asString()).isEqualTo("unchanged");

        // Quellenangabe im Katalog für Geräte und „Hilfe und Rechtliches“
        JsonNode catalog = read(perform(member, get("/api/equipment-catalog"), null).andExpect(status().isOk()));
        assertThat(catalog.get("sources").toString()).contains(source.toString(), "Gerätedaten: Beispielwerk " + token);
    }

    @Test
    void aSourceNeedsAPassedTrialAndTheTrialChangesNothing() throws Exception {
        TestUser admin = admin(newUser());
        String token = token();
        UUID source = source(admin, manufacturer(admin, "Probewerk " + token));

        perform(admin, post(BASE + "/" + source + "/activate"), null).andExpect(status().isConflict());
        perform(admin, post(BASE + "/" + source + "/trial"), null).andExpect(status().isConflict());

        JsonNode trial = upload(admin, source, sample(), "2026-11-30");
        assertThat(trial.get("status").asString()).isEqualTo("success");
        assertThat(trial.get("created").asInt()).isEqualTo(8);
        assertThat(trial.get("preview").get("samples").get("created").toString()).contains("Leg Press 45°");
        assertThat(jdbc.queryForObject("select count(*) from equipment_model where source_id = ?", Long.class, source)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from catalog_review_item where source_id = ?", Long.class, source)).isZero();

        // Eine vorbereitete Datei scheitert im Probelauf mit Grund und macht die Freigabe ungültig
        JsonNode bad = upload(admin, source, "article_number,model_name\nA-1,=HYPERLINK(\"x\")\n", "2026-11-30");
        assertThat(bad.get("errors").asInt()).isEqualTo(1);
        assertThat(bad.get("preview").get("rowErrors").get(0).get("reason").asString()).isEqualTo("formula");
        JsonNode html = upload(admin, source, "<html><body>nicht gefunden</body></html>", "2026-11-30");
        assertThat(html.get("status").asString()).isEqualTo("failed");
        assertThat(html.get("errorKind").asString()).isEqualTo("missing-column");
        perform(admin, post(BASE + "/" + source + "/activate"), null).andExpect(status().isConflict());

        // Nur für die Administration
        perform(newUser(), get(BASE), null).andExpect(status().isForbidden());
    }

    @Test
    void theMatrixListLoadsWithTypesAndHoldsOnlyTheOpenOnes() throws Exception {
        // Eigene Modellliste von Matrix (ADR 0117): Probelauf, Aktivieren, Abfrage; ohne Gewichtsangaben
        TestUser admin = admin(newUser());
        UUID source = source(admin, manufacturer(admin, "Matrix " + token()));
        String csv = Files.readString(Path.of("docs/hersteller/matrix/matrix-produktliste.csv"));
        long rows = csv.lines().skip(1).filter(line -> !line.isBlank()).count();

        JsonNode trial = upload(admin, source, csv, "2026-12-06");
        assertThat(trial.get("status").asString()).isEqualTo("success");
        assertThat(trial.get("errors").asInt()).isZero();
        assertThat(trial.get("created").asLong()).isEqualTo(rows);
        perform(admin, post(BASE + "/" + source + "/activate"), null).andExpect(status().isOk());
        JsonNode run = read(perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk()));
        assertThat(run.get("created").asLong()).isEqualTo(rows);

        assertThat(jdbc.queryForObject("select count(*) from equipment_model where source_id = ? and catalog_hold", Long.class, source)).isEqualTo(14);
        assertThat(jdbc.queryForObject("select count(*) from equipment_model where source_id = ? and not catalog_hold and device_type_id is null", Long.class, source)).isZero();
        assertThat(jdbc.queryForObject("select count(*) from equipment_model where source_id = ? and weight_max is not null", Long.class, source)).isZero();
        assertThat(jdbc.queryForObject("select device_type_id from equipment_model where source_id = ? and external_id = 'mg-pl70'", String.class, source)).isEqualTo("eq-leg-press-45");
        assertThat(jdbc.queryForObject("select device_type_id from equipment_model where source_id = ? and external_id = 'cardio-performance-treadmill'", String.class, source)).isEqualTo("eq-treadmill");
    }

    @Test
    void threeFailuresInARowPauseTheSourceWithAnAlarmValue() throws Exception {
        TestUser admin = admin(newUser());
        UUID source = activeFileSource(admin, token(), sample());
        perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk());

        // Die nächste Datei ist unlesbar: drei Läufe scheitern, danach pausiert die Quelle
        upload(admin, source, "nur,falsche,spalten\n1,2,3\n", "2026-12-01");
        for (int i = 0; i < 3; i++) {
            JsonNode run = read(perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk()));
            assertThat(run.get("status").asString()).isEqualTo("failed");
            assertThat(run.get("errorKind").asString()).isEqualTo("missing-column");
        }
        JsonNode paused = sourceDto(admin, source);
        assertThat(paused.get("state").asString()).isEqualTo("paused");
        assertThat(paused.get("consecutiveFailures").asInt()).isEqualTo(3);
        assertThat(meters.get("gymprint.catalog.sources.paused").gauge().value()).isGreaterThanOrEqualTo(1);
        assertThat(sources.openItems()).isGreaterThanOrEqualTo(1);

        // Pausiert fragt der Zeitplan nicht ab; eine gute Datei und „Jetzt abfragen“ heben die Pause auf
        clock.advance(Duration.ofDays(30));
        sources.scheduledRun();
        assertThat(read(perform(admin, get(BASE + "/" + source + "/runs"), null)).get(0).get("trigger").asString()).isEqualTo("manual");
        upload(admin, source, sample().replace("Lat Pulldown,Beispielwerk", "Lat Pulldown Pro,Beispielwerk"), "2026-12-02");
        JsonNode ok = read(perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk()));
        assertThat(ok.get("status").asString()).isEqualTo("success");
        assertThat(ok.get("updated").asInt()).isEqualTo(1);
        JsonNode resumed = sourceDto(admin, source);
        assertThat(resumed.get("state").asString()).isEqualTo("active");
        assertThat(resumed.get("consecutiveFailures").asInt()).isZero();
    }

    @Test
    void reviewItemsTakeEffectOnlyAfterApproval() throws Exception {
        TestUser admin = admin(newUser());
        TestUser member = newUser();
        String token = token();
        String maker = "Prüfwerk " + token;
        // Ein Mitglied hat die Beinpresse schon selbst erfasst
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", "Leg Press 45");
        body.put("typeId", "eq-machine");
        body.put("manufacturerText", maker);
        body.put("exerciseIds", List.of());
        UUID memberModel = id(read(perform(member, post("/api/equipment-models"), body).andExpect(status().isCreated())).get("model"));
        UUID gym = gym(member, "Prüfstudio " + token);
        UUID device = id(adopt(member, gym, memberModel, Map.of("weightMax", 320)));

        String csv =
            String.join(",", "article_number", "model_name", "equipment_type", "weight_kind", "weight_min", "weight_max", "weight_step", "weight_unit", "exercises") +
            "\nPW-1,Leg Press 45°,Leg Press,plates,0,400,2.5,kg,Gänzlich unbekannte Übung " + token +
            "\nPW-2,Glute Drive " + token + ",Völlig neuer Typ,plates,0,200,2.5,kg,\n";
        UUID source = source(admin, manufacturer(admin, maker));
        upload(admin, source, csv, "2026-11-30");
        perform(admin, post(BASE + "/" + source + "/activate"), null).andExpect(status().isOk());
        JsonNode run = read(perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk()));
        assertThat(run.get("review").asInt()).isEqualTo(3);
        UUID legPress = model(source, "PW-1");

        List<JsonNode> open = reviews(admin, source);
        JsonNode exercise = only(open, "uncertain-exercise");
        assertThat(exercise.get("detailText").asString()).isEqualTo("Gänzlich unbekannte Übung " + token);
        JsonNode duplicate = only(open, "manufacturer-duplicate");
        assertThat(duplicate.get("modelId").asString()).isEqualTo(memberModel.toString());
        assertThat(duplicate.get("suggestedModelId").asString()).isEqualTo(legPress.toString());
        assertThat(duplicate.get("gyms").asLong()).isEqualTo(1);
        // Ohne Freigabe: Übung fehlt, Gym-Gerät hängt am Mitgliederdatensatz, das Modell ohne Typ bleibt verborgen
        assertThat(jdbc.queryForObject("select count(*) from equipment_model_exercise where equipment_model_id = ? and exercise_id = ?", Long.class, legPress, LEG_PRESS_CALF)).isZero();
        assertThat(item(equipment(member, gym), device).get("modelId").asString()).isEqualTo(memberModel.toString());
        UUID held = model(source, "PW-2");
        assertThat(read(perform(member, get("/api/equipment-models?q=glute+drive+" + token), null).andExpect(status().isOk())).get("items")).isEmpty();

        perform(admin, post(BASE + "/reviews/" + id(exercise) + "/approve"), Map.of("exerciseId", LEG_PRESS_CALF)).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select count(*) from equipment_model_exercise where equipment_model_id = ? and exercise_id = ?", Long.class, legPress, LEG_PRESS_CALF)).isEqualTo(1);

        perform(admin, post(BASE + "/reviews/" + id(duplicate) + "/approve"), null).andExpect(status().isNoContent());
        JsonNode merged = item(equipment(member, gym), device);
        assertThat(merged.get("modelId").asString()).isEqualTo(legPress.toString());
        assertThat(merged.get("weightMax").decimalValue()).as("abweichender Wert bleibt").isEqualByComparingTo("320");

        // Unbekannter Typ: über die Vorschläge des Gerätekatalogs freigeben, dann auffindbar
        JsonNode suggestion = null;
        for (JsonNode item : read(perform(admin, get("/api/admin/equipment-catalog/suggestions"), null).andExpect(status().isOk()))) {
            if (item.get("modelId").asString().equals(held.toString()) && "unknown-type".equals(item.get("kind").asString())) {
                suggestion = item;
            }
        }
        assertThat(suggestion).isNotNull();
        perform(admin, post("/api/admin/equipment-catalog/suggestions/" + id(suggestion) + "/approve"), Map.of("deviceTypeId", "eq-hip-thrust")).andExpect(status().isOk());
        assertThat(jdbc.queryForObject("select catalog_hold from equipment_model where id = ?", Boolean.class, held)).isFalse();
        assertThat(read(perform(member, get("/api/equipment-models?q=glute+drive+" + token), null).andExpect(status().isOk())).get("items")).isNotEmpty();
        assertThat(reviews(admin, source)).isEmpty();
    }

    /**
     * #134: Prüfliste mit Filter nach Quelle, Abfrage und Art, Sammelfreigabe nur für sichere Vorschläge, Detail einer
     * Abfrage mit Vorher und Nachher, Spaltenvorschau, Formatprüfung und „Quelle beenden“ (ADR 0103).
     */
    @Test
    void administratorsReviewRunsApproveSafeSuggestionsAndEndASource() throws Exception {
        TestUser admin = admin(newUser());
        TestUser member = newUser();
        String token = token();
        String csv =
            String.join(",", "article_number", "model_name", "equipment_type", "weight_kind", "weight_min", "weight_max", "weight_step", "weight_unit", "exercises") +
            "\nEW-1,Leg Press 45°,Leg Press,plates,0,400,2.5,kg,Leg Press Calf Raises|Gänzlich unbekannte Übung " + token +
            "\nEW-2,Glute Drive " + token + ",Hip Thrust Station Pro,plates,0,200,2.5,kg,\n";
        UUID source = source(admin, manufacturer(admin, "Endwerk " + token));

        // Probelauf mit Spaltenvorschau (erste Zeilen je Zielspalte); fremde Formate weist das Hochladen ab
        JsonNode trial = upload(admin, source, csv, "2026-11-30");
        JsonNode columns = trial.get("preview").get("columns");
        JsonNode name = null;
        for (JsonNode column : columns) {
            if ("model_name".equals(column.get("column").asString())) {
                name = column;
            }
        }
        assertThat(name).isNotNull();
        assertThat(name.get("fileColumn").asString()).isEqualTo("model_name");
        assertThat(name.get("samples").get(0).asString()).isEqualTo("Leg Press 45°");
        mockMvc
            .perform(
                post(BASE + "/" + source + "/files")
                    .param("dataAsOf", "2026-11-30")
                    .with(login(admin))
                    .with(csrf())
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .content(new byte[] { '%', 'P', 'D', 'F', '-', '1', 0, 1 })
            )
            .andExpect(status().isBadRequest());
        // Der Probelauf hat ein Detail mit den neuen Modellen, aber keine Prüfpunkte (zurückgerollt)
        JsonNode trialDetail = read(perform(admin, get(BASE + "/" + source + "/runs/" + id(trial)), null).andExpect(status().isOk()));
        assertThat(trialDetail.get("changes")).hasSize(2);
        assertThat(trialDetail.get("reviews")).isEmpty();

        perform(admin, post(BASE + "/" + source + "/activate"), null).andExpect(status().isOk());
        JsonNode run = read(perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk()));
        assertThat(run.get("review").asInt()).isEqualTo(3);
        UUID runId = id(run);
        JsonNode detail = read(perform(admin, get(BASE + "/" + source + "/runs/" + runId), null).andExpect(status().isOk()));
        assertThat(detail.get("changes")).hasSize(2);
        assertThat(detail.get("changes").get(0).get("kind").asString()).isEqualTo("created");
        assertThat(detail.get("reviews")).hasSize(3);
        assertThat(sourceDto(admin, source).get("openReviews").asLong()).isEqualTo(3);
        assertThat(sourceDto(admin, source).get("running").asBoolean()).isFalse();

        // Filter: Quelle, Abfrage, Art; unbekannter Typ mit Vorschlag der Regel
        JsonNode byRun = read(perform(admin, get(BASE + "/reviews").param("sourceId", source.toString()).param("runId", runId.toString()), null).andExpect(status().isOk()));
        assertThat(byRun).hasSize(3);
        JsonNode type = read(perform(admin, get(BASE + "/reviews").param("sourceId", source.toString()).param("kind", "unknown-type"), null).andExpect(status().isOk()));
        assertThat(type).hasSize(1);
        assertThat(type.get(0).get("suggestedDeviceTypeId").asString()).isEqualTo("eq-hip-thrust");
        assertThat(type.get(0).get("suggestionOrigin").asString()).isEqualTo("rule");
        assertThat(type.get(0).get("sourceName").asString()).isEqualTo("Endwerk " + token);
        perform(admin, get(BASE + "/reviews").param("kind", "member-duplicate"), null).andExpect(status().isBadRequest());

        // Sammelfreigabe: nur der sichere Übungsvorschlag wirkt, der unsichere und der Typ bleiben offen
        JsonNode exercises = read(perform(admin, get(BASE + "/reviews").param("sourceId", source.toString()).param("kind", "uncertain-exercise"), null));
        assertThat(exercises).hasSize(2);
        List<String> ids = new ArrayList<>();
        exercises.forEach(item -> ids.add(item.get("id").asString()));
        ids.add(type.get(0).get("id").asString());
        JsonNode bulk = read(perform(admin, post(BASE + "/reviews/approve-all"), Map.of("ids", ids)).andExpect(status().isOk()));
        assertThat(bulk.get("approved").asInt()).isEqualTo(1);
        assertThat(bulk.get("skipped").asInt()).isEqualTo(2);
        UUID legPress = model(source, "EW-1");
        assertThat(jdbc.queryForObject("select count(*) from equipment_model_exercise where equipment_model_id = ? and exercise_id = ?", Long.class, legPress, LEG_PRESS_CALF)).isEqualTo(1);

        // Unbekannter Typ direkt in der Prüfliste zuweisen
        perform(admin, post(BASE + "/reviews/" + id(type.get(0)) + "/approve"), Map.of("deviceTypeId", "eq-hip-thrust")).andExpect(status().isNoContent());
        assertThat(jdbc.queryForObject("select catalog_hold from equipment_model where id = ?", Boolean.class, model(source, "EW-2"))).isFalse();

        // Geänderte Fassung: Detail mit Vorher und Nachher und betroffenen Gym-Geräten
        UUID gym = gym(member, "Endstudio " + token);
        UUID device = id(adopt(member, gym, legPress, Map.of()));
        upload(admin, source, csv.replace("plates,0,400,2.5", "plates,0,450,2.5"), "2026-12-01");
        JsonNode changed = read(perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isOk()));
        JsonNode update = read(perform(admin, get(BASE + "/" + source + "/runs/" + id(changed)), null)).get("changes").get(0);
        assertThat(update.get("kind").asString()).isEqualTo("updated");
        assertThat(update.get("before").get("weightMax").asString()).isEqualTo("400");
        assertThat(update.get("after").get("weightMax").asString()).isEqualTo("450");
        assertThat(update.get("equipment").asInt()).isEqualTo(1);

        // Quelle beenden: Rückfrage mit Anzahl, falsche Anzahl = 409; danach eingestellt, ohne Herstellerangaben, Werte bleiben
        JsonNode impact = read(perform(admin, get(BASE + "/" + source + "/end-impact"), null).andExpect(status().isOk()));
        assertThat(impact.get("models").asLong()).isEqualTo(2);
        assertThat(impact.get("equipment").asLong()).isEqualTo(1);
        perform(admin, post(BASE + "/" + source + "/end"), Map.of("models", 1)).andExpect(status().isConflict());
        JsonNode ended = read(perform(admin, post(BASE + "/" + source + "/end"), Map.of("models", 2)).andExpect(status().isOk()));
        assertThat(ended.get("state").asString()).isEqualTo("ended");
        assertThat(ended.get("attribution").isNull()).isTrue();
        assertThat(jdbc.queryForObject("select count(*) from equipment_model where source_id = ?", Long.class, source)).isZero();
        Map<String, Object> after = jdbc.queryForMap("select status, origin, external_id, article_number, product_line from equipment_model where id = ?", legPress);
        assertThat(after.get("status")).isEqualTo("discontinued");
        assertThat(after.get("origin")).isEqualTo("member");
        assertThat(after.get("external_id")).isNull();
        assertThat(after.get("article_number")).isNull();
        assertThat(item(equipment(member, gym), device).get("weightMax").decimalValue()).isEqualByComparingTo("450");
        assertThat(reviews(admin, source)).isEmpty();
        perform(admin, post(BASE + "/" + source + "/run"), null).andExpect(status().isBadRequest());
        perform(admin, post(BASE + "/" + source + "/end"), Map.of("models", 0)).andExpect(status().isBadRequest());
    }

    // --- Hilfen ---

    private String sample() throws Exception {
        return Files.readString(SAMPLE, StandardCharsets.UTF_8);
    }

    private UUID activeFileSource(TestUser admin, String token, String csv) throws Exception {
        UUID source = source(admin, manufacturer(admin, "Beispielwerk " + token));
        long version = sourceDto(admin, source).get("version").asLong();
        perform(admin, org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put(BASE + "/" + source), sourceBody(version, null, "Gerätedaten: Beispielwerk " + token)).andExpect(status().isOk());
        upload(admin, source, csv, "2026-11-30");
        perform(admin, post(BASE + "/" + source + "/activate"), null).andExpect(status().isOk());
        return source;
    }

    private UUID manufacturer(TestUser admin, String name) throws Exception {
        return id(read(perform(admin, post("/api/admin/equipment-catalog/manufacturers"), Map.of("name", name)).andExpect(status().isCreated())));
    }

    private UUID source(TestUser admin, UUID manufacturer) throws Exception {
        return id(read(perform(admin, post(BASE), sourceBody(null, manufacturer, null)).andExpect(status().isCreated())));
    }

    private static Map<String, Object> sourceBody(Long version, UUID manufacturer, String attribution) {
        Map<String, Object> body = new LinkedHashMap<>();
        if (version != null) {
            body.put("version", version);
        }
        if (manufacturer != null) {
            body.put("manufacturerId", manufacturer);
            body.put("kind", "file");
        }
        body.put("intervalDays", 7);
        body.put("licenseRef", "docs/hersteller/quellen.md#beispielwerk");
        body.put("attribution", attribution);
        body.put("columnMapping", Map.of());
        return body;
    }

    private JsonNode upload(TestUser admin, UUID source, String content, String dataAsOf) throws Exception {
        return read(
            mockMvc
                .perform(
                    post(BASE + "/" + source + "/files")
                        .param("dataAsOf", dataAsOf)
                        .with(login(admin))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_OCTET_STREAM)
                        .content(content.getBytes(StandardCharsets.UTF_8))
                )
                .andExpect(status().isOk())
        );
    }

    private JsonNode sourceDto(TestUser admin, UUID source) throws Exception {
        for (JsonNode item : read(perform(admin, get(BASE), null).andExpect(status().isOk()))) {
            if (item.get("id").asString().equals(source.toString())) {
                return item;
            }
        }
        throw new AssertionError("no source " + source);
    }

    private List<JsonNode> reviews(TestUser admin, UUID source) throws Exception {
        Set<String> models = new java.util.HashSet<>(jdbc.queryForList("select id::text from equipment_model where source_id = ?", String.class, source));
        List<JsonNode> items = new ArrayList<>();
        for (JsonNode item : read(perform(admin, get(BASE + "/reviews"), null).andExpect(status().isOk()))) {
            String suggested = item.get("suggestedModelId").isNull() ? null : item.get("suggestedModelId").asString();
            if (models.contains(item.get("modelId").asString()) || models.contains(suggested)) {
                items.add(item);
            }
        }
        return items;
    }

    private static JsonNode only(List<JsonNode> items, String kind) {
        List<JsonNode> found = items.stream().filter(item -> kind.equals(item.get("kind").asString())).toList();
        assertThat(found).hasSize(1);
        return found.getFirst();
    }

    private static JsonNode first(JsonNode items, String kind) {
        for (JsonNode item : items) {
            if (kind.equals(item.get("kind").asString())) {
                return item;
            }
        }
        throw new AssertionError("no history entry " + kind);
    }

    private UUID model(UUID source, String externalId) {
        return UUID.fromString(jdbc.queryForObject("select id::text from equipment_model where source_id = ? and external_id = ?", String.class, source, externalId));
    }

    private UUID gym(TestUser user, String name) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("name", name);
        body.put("city", name + " Stadt");
        body.put("country", "DE");
        body.put("createDespiteDuplicates", true);
        return id(read(perform(user, post("/api/gyms"), body).andExpect(status().isCreated())));
    }

    private JsonNode adopt(TestUser user, UUID gymId, UUID modelId, Map<String, Object> values) throws Exception {
        Map<String, Object> body = new LinkedHashMap<>(values);
        body.put("modelId", modelId);
        return read(perform(user, post("/api/gyms/" + gymId + "/equipment"), body).andExpect(status().isCreated()));
    }

    private JsonNode equipment(TestUser user, UUID gymId) throws Exception {
        return read(perform(user, get("/api/gyms/" + gymId + "/equipment"), null).andExpect(status().isOk()));
    }

    private static JsonNode item(JsonNode list, UUID id) {
        for (JsonNode area : list.get("areas")) {
            for (JsonNode item : area.get("items")) {
                if (item.get("id").asString().equals(id.toString())) {
                    return item;
                }
            }
        }
        throw new AssertionError("no equipment " + id);
    }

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

    private ResultActions perform(TestUser user, MockHttpServletRequestBuilder request, Object body) throws Exception {
        request.with(login(user)).with(csrf());
        if (body != null) {
            request.contentType(MediaType.APPLICATION_JSON).content(json.writeValueAsString(body));
        }
        return mockMvc.perform(request);
    }

    private JsonNode read(ResultActions actions) throws Exception {
        return json.readTree(actions.andReturn().getResponse().getContentAsString());
    }

    private static UUID id(JsonNode node) {
        return UUID.fromString(node.isString() ? node.asString() : node.get("id").asString());
    }

    private static String token() {
        return Long.toString(ThreadLocalRandom.current().nextLong(1L << 40, 1L << 41), 36);
    }
}

package app.gymprint.sync;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import app.gymprint.example.domain.ExampleNote;
import app.gymprint.example.repository.ExampleNoteRepository;
import app.gymprint.example.service.ExampleNoteSyncHandler;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncFeedService;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.test.AbstractRepositoryIT;
import app.gymprint.test.TestIds;
import app.gymprint.test.TestUser;
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Akzeptanzkriterien aus #48: Idempotenz, Konfliktregeln, Löschen gewinnt, lückenlose Änderungsfolge, fremde IDs. */
@Import(SyncIT.VersionedHandlerConfig.class)
class SyncIT extends AbstractRepositoryIT {

    private static final String NOTE = ExampleNoteSyncHandler.ENTITY;
    private static final String VERSIONED = "example-note-versioned";

    /** Dieselbe Notiz mit Versionsprüfung (Pläne, Programme), um die Regel ohne zweite Testtabelle zu prüfen. */
    @TestConfiguration(proxyBeanMethods = false)
    static class VersionedHandlerConfig {

        @Bean
        ExampleNoteSyncHandler versionedNoteHandler(ExampleNoteRepository notes, SyncChangeRecorder changes, Clock clock, SyncProperties properties) {
            return new ExampleNoteSyncHandler(notes, changes, clock, properties) {
                @Override
                public String entity() {
                    return VERSIONED;
                }

                @Override
                public ConflictRule conflictRule() {
                    return ConflictRule.VERSION_CHECK;
                }
            };
        }
    }

    @Autowired
    private JsonMapper json;

    @Autowired
    private ExampleNoteRepository notes;

    @Autowired
    private SyncChangeRecorder recorder;

    @Autowired
    private SyncFeedService feed;

    @Autowired
    private PlatformTransactionManager transactions;

    @Test
    void theSameBatchTwiceTakesEffectOnceAndAnswersIdentically() throws Exception {
        TestUser user = newUser();
        UUID id = TestIds.id();
        Instant now = Instant.now();
        List<Map<String, Object>> batch = List.of(
            op(NOTE, id, "CREATE", null, Map.of("text", "Kniebeuge", "color", "cyan"), now),
            op(NOTE, id, "UPDATE", 0L, Map.of("text", "Kniebeuge 5 × 5"), now.plusSeconds(1))
        );

        String first = push(user, batch).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String second = push(user, batch).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();

        assertThat(second).isEqualTo(first);
        JsonNode results = json.readTree(first).get("results");
        assertThat(results.get(0).get("status").asString()).isEqualTo("APPLIED");
        assertThat(results.get(0).has("version")).as("Version 0 fehlt nicht in der Antwort").isTrue();
        assertThat(results.get(1).get("version").asLong()).isEqualTo(1);
        ExampleNote note = notes.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(note.getVersion()).as("zweiter Stapel ändert nichts").isEqualTo(1);
        assertThat(note.getText()).isEqualTo("Kniebeuge 5 × 5");
        assertThat(feed.changes(user.ownerId(), 0, null).changes()).extracting(SyncFeedService.ChangeDto::kind).containsExactly(
            SyncChangeKind.CREATED,
            SyncChangeKind.UPDATED
        );
    }

    @Test
    void differentFieldsAreMergedAndTheNewerTimestampWinsOnTheSameField() throws Exception {
        TestUser user = newUser();
        UUID id = TestIds.id();
        Instant t0 = Instant.now().minus(1, ChronoUnit.HOURS);
        pushOne(user, op(NOTE, id, "CREATE", null, Map.of("text", "Rudern", "color", "cyan"), t0));

        // Gerät A ändert offline den Text, Gerät B die Farbe; beide auf Version 0
        pushOne(user, op(NOTE, id, "UPDATE", 0L, Map.of("text", "Rudern einarmig"), t0.plusSeconds(60)));
        pushOne(user, op(NOTE, id, "UPDATE", 0L, Map.of("color", "violet"), t0.plusSeconds(30)));
        ExampleNote merged = notes.findByIdAndOwnerId(id, user.ownerId()).orElseThrow();
        assertThat(merged.getText()).isEqualTo("Rudern einarmig");
        assertThat(merged.getColor()).isEqualTo("violet");

        // Dasselbe Feld: Die später gesendete, aber ältere Änderung verliert und kommt als verworfen zurück
        pushOne(user, op(NOTE, id, "UPDATE", 0L, Map.of("text", "jünger"), t0.plusSeconds(120)));
        JsonNode older = pushOne(user, op(NOTE, id, "UPDATE", 0L, Map.of("text", "älter"), t0.plusSeconds(90)));
        assertThat(older.get("status").asString()).isEqualTo("APPLIED");
        assertThat(older.get("discardedFields").get(0).asString()).isEqualTo("text");
        assertThat(older.get("server").get("text").asString()).isEqualTo("jünger");
        assertThat(notes.findByIdAndOwnerId(id, user.ownerId()).orElseThrow().getText()).isEqualTo("jünger");
    }

    @Test
    void timestampsFromTheFutureAreCappedAtFiveMinutes() throws Exception {
        TestUser user = newUser();
        UUID id = TestIds.id();
        Instant now = Instant.now();
        pushOne(user, op(NOTE, id, "CREATE", null, Map.of("text", "Start"), now));
        // Gerät mit falsch gehender Uhr (ein Jahr vor) …
        pushOne(user, op(NOTE, id, "UPDATE", 0L, Map.of("text", "Uhr geht vor"), now.plus(365, ChronoUnit.DAYS)));
        // … blockiert nicht dauerhaft: Eine Änderung sechs Minuten später gewinnt
        Thread.sleep(10);
        JsonNode later = pushOne(user, op(NOTE, id, "UPDATE", 1L, Map.of("text", "richtig"), Instant.now().plus(6, ChronoUnit.MINUTES)));
        assertThat(later.has("discardedFields")).isFalse();
        assertThat(notes.findByIdAndOwnerId(id, user.ownerId()).orElseThrow().getText()).isEqualTo("richtig");
    }

    @Test
    void deleteWinsAgainstUpdateAndTheClientIsTold() throws Exception {
        TestUser user = newUser();
        UUID id = TestIds.id();
        Instant now = Instant.now();
        pushOne(user, op(NOTE, id, "CREATE", null, Map.of("text", "Dips"), now));
        pushOne(user, op(NOTE, id, "DELETE", 0L, null, now.plusSeconds(1)));

        // Das andere Gerät hat offline noch geändert, mit jüngerem Zeitpunkt
        JsonNode update = pushOne(user, op(NOTE, id, "UPDATE", 0L, Map.of("text", "Dips mit Gewicht"), now.plusSeconds(60)));
        assertThat(update.get("status").asString()).isEqualTo("DISCARDED");
        assertThat(update.get("errorKey").asString()).isEqualTo("error.sync.deleted");
        assertThat(notes.findByIdAndOwnerId(id, user.ownerId())).isEmpty();
        // Ein zweites Löschen ist einfach erledigt
        assertThat(pushOne(user, op(NOTE, id, "DELETE", 0L, null, now.plusSeconds(61))).get("status").asString()).isEqualTo("APPLIED");
        assertThat(feed.changes(user.ownerId(), 0, null).changes()).extracting(SyncFeedService.ChangeDto::kind).containsExactly(
            SyncChangeKind.CREATED,
            SyncChangeKind.DELETED
        );
    }

    @Test
    void foreignObjectsAreRejectedLikeUnknownOnesAndStopOnlyDependentOperations() throws Exception {
        TestUser owner = newUser();
        TestUser stranger = newUser();
        UUID id = TestIds.id();
        Instant now = Instant.now();
        pushOne(owner, op(NOTE, id, "CREATE", null, Map.of("text", "privat"), now));

        UUID unknown = TestIds.id();
        UUID own = TestIds.id();
        JsonNode results = json
            .readTree(
                push(
                    stranger,
                    List.of(
                        op(NOTE, id, "UPDATE", 0L, Map.of("text", "übernommen"), now),
                        op(NOTE, id, "DELETE", 0L, null, now),
                        op(NOTE, id, "CREATE", null, Map.of("text", "gleiche ID"), now),
                        op(NOTE, unknown, "UPDATE", 0L, Map.of("text", "x"), now),
                        op(NOTE, own, "CREATE", null, Map.of("text", "eigene"), now)
                    )
                )
                    .andExpect(status().isOk())
                    .andReturn()
                    .getResponse()
                    .getContentAsString()
            )
            .get("results");

        // Fremd und unbekannt sehen gleich aus; spätere Operationen auf dasselbe Objekt hängen davon ab
        assertThat(results.get(0).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(results.get(1).get("errorKey").asString()).isEqualTo("error.sync.dependencyFailed");
        assertThat(results.get(2).get("errorKey").asString()).isEqualTo("error.sync.dependencyFailed");
        assertThat(results.get(3).get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(results.get(3).get("type").asString()).isEqualTo(results.get(0).get("type").asString());
        // Eine unabhängige Operation läuft weiter
        assertThat(results.get(4).get("status").asString()).isEqualTo("APPLIED");

        // Anlegen mit einer fremden ID verrät sie ebenfalls nicht
        JsonNode takeover = pushOne(stranger, op(NOTE, id, "CREATE", null, Map.of("text", "gleiche ID"), now));
        assertThat(takeover.get("errorKey").asString()).isEqualTo("error.notFound");
        assertThat(notes.findByIdAndOwnerId(id, owner.ownerId()).orElseThrow().getText()).isEqualTo("privat");
        assertThat(feed.changes(stranger.ownerId(), 0, null).changes()).singleElement().satisfies(change -> assertThat(change.id()).isEqualTo(own));
    }

    @Test
    void versionCheckReportsAConflictWithTheServerState() throws Exception {
        TestUser user = newUser();
        UUID id = TestIds.id();
        Instant now = Instant.now();
        pushOne(user, op(VERSIONED, id, "CREATE", null, Map.of("text", "Plan A"), now));
        pushOne(user, op(VERSIONED, id, "UPDATE", 0L, Map.of("text", "Plan A, Gerät 1"), now));

        JsonNode stale = pushOne(user, op(VERSIONED, id, "UPDATE", 0L, Map.of("text", "Plan A, Gerät 2"), now.plusSeconds(10)));
        assertThat(stale.get("status").asString()).isEqualTo("CONFLICT");
        assertThat(stale.get("version").asLong()).isEqualTo(1);
        assertThat(stale.get("server").get("text").asString()).isEqualTo("Plan A, Gerät 1");
    }

    @Test
    void invalidAndUnknownInputIsRejected() throws Exception {
        TestUser user = newUser();
        Instant now = Instant.now();
        JsonNode unknownEntity = pushOne(user, op("plan-from-the-future", TestIds.id(), "CREATE", null, Map.of(), now));
        assertThat(unknownEntity.get("errorKey").asString()).isEqualTo("error.sync.unknownEntity");
        JsonNode unknownField = pushOne(user, op(NOTE, TestIds.id(), "CREATE", null, Map.of("owner", "x"), now));
        assertThat(unknownField.get("errorKey").asString()).isEqualTo("error.sync.unknownField");
        JsonNode invalid = pushOne(user, op(NOTE, TestIds.id(), "CREATE", null, Map.of("text", 42), now));
        assertThat(invalid.get("errorKey").asString()).isEqualTo("error.validation");

        // Mehr als 200 Operationen sind kein gültiger Stapel
        List<Map<String, Object>> tooMany = new ArrayList<>();
        for (int i = 0; i < 201; i++) {
            tooMany.add(op(NOTE, TestIds.id(), "CREATE", null, Map.of("text", "n" + i), now));
        }
        push(user, tooMany).andExpect(status().isBadRequest());
        mockMvc.perform(get("/api/sync/changes").param("since", "-1").with(user.login())).andExpect(status().isBadRequest());
    }

    @Test
    void changesArePagedAndSnapshotStreamsTheCurrentStateWithItsSequence() throws Exception {
        TestUser user = newUser();
        Instant now = Instant.now();
        for (int i = 0; i < 3; i++) {
            pushOne(user, op(NOTE, TestIds.id(), "CREATE", null, Map.of("text", "Übung " + i), now));
        }
        JsonNode page = getJson(user, get("/api/sync/changes").param("since", "0").param("limit", "2"));
        assertThat(page.get("changes")).hasSize(2);
        assertThat(page.get("more").asBoolean()).isTrue();
        assertThat(page.get("changes").get(0).get("data").get("text").asString()).isEqualTo("Übung 0");
        JsonNode rest = getJson(user, get("/api/sync/changes").param("since", page.get("next").asString()));
        assertThat(rest.get("changes")).hasSize(1);
        assertThat(rest.get("more").asBoolean()).isFalse();

        MvcResult result = mockMvc.perform(get("/api/sync/snapshot").with(user.login())).andExpect(status().isOk()).andReturn();
        assertThat(result.getRequest().isAsyncStarted()).isFalse();
        String body = result.getResponse().getContentAsString();
        JsonNode snapshot = json.readTree(body);
        assertThat(snapshot.get("seq").asLong()).isEqualTo(rest.get("next").asLong());
        assertThat(snapshot.get("entities").get(NOTE)).hasSize(3);
        assertThat(snapshot.get("entities").get(NOTE).get(0).get("version").asLong()).isZero();
    }

    @Test
    void endpointsNeedSignInAndConsent() throws Exception {
        mockMvc.perform(get("/api/sync/changes")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/sync/changes").with(newUserWithoutConsent().login())).andExpect(status().isForbidden());
    }

    /**
     * Falle bei parallelen Transaktionen: T1 vergibt eine Folge-Nummer und committet absichtlich spät, T2 schreibt
     * währenddessen. Ein Gerät, das laufend abfragt und seinen Stand weiterschiebt, darf trotzdem nichts verpassen.
     */
    @Test
    void changesHaveNoGapsWhenAnEarlierTransactionCommitsLate() throws Exception {
        UUID owner = newOwner();
        long start = feed.changes(owner, 0, null).next();
        UUID slow = TestIds.id();
        UUID fast = TestIds.id();
        CountDownLatch slowHasNumber = new CountDownLatch(1);

        CompletableFuture<Void> slowWriter = CompletableFuture.runAsync(() ->
            tx.executeWithoutResult(status -> {
                recorder.record(owner, NOTE, slow, SyncChangeKind.CREATED, 0);
                // Nach der Vergabe der Nummer (Synchronisation des Recorders läuft zuerst) den Commit verzögern
                TransactionSynchronizationManager.registerSynchronization(
                    new TransactionSynchronization() {
                        @Override
                        public void beforeCommit(boolean readOnly) {
                            slowHasNumber.countDown();
                            sleep(1500);
                        }
                    }
                );
            })
        );
        assertThat(slowHasNumber.await(10, TimeUnit.SECONDS)).isTrue();
        CompletableFuture<Void> fastWriter = CompletableFuture.runAsync(() ->
            tx.executeWithoutResult(status -> recorder.record(owner, NOTE, fast, SyncChangeKind.CREATED, 0))
        );

        // Gerät fragt laufend ab und merkt sich nur die letzte Folge-Nummer
        List<UUID> seen = new ArrayList<>();
        long cursor = start;
        while (!(slowWriter.isDone() && fastWriter.isDone())) {
            SyncFeedService.ChangesDto changes = feed.changes(owner, cursor, null);
            changes.changes().forEach(change -> seen.add(change.id()));
            cursor = changes.next();
            sleep(20);
        }
        slowWriter.get(10, TimeUnit.SECONDS);
        fastWriter.get(10, TimeUnit.SECONDS);
        feed.changes(owner, cursor, null).changes().forEach(change -> seen.add(change.id()));

        assertThat(seen).containsExactly(slow, fast);
    }

    /**
     * Eine eigene Transaktion innerhalb einer anderen (REQUIRES_NEW, z. B. ein Protokoll oder ein Teilschritt) meldet
     * ihre Änderungen mit ihrem eigenen Commit, nicht mit dem der äußeren: Rollt die äußere zurück, bleibt die innere
     * Änderung in der Folge; rollt die innere zurück, erscheint sie nicht.
     */
    @Test
    void nestedTransactionsRecordTheirChangesWithTheirOwnCommit() {
        UUID owner = newOwner();
        UUID outer = TestIds.id();
        UUID inner = TestIds.id();
        UUID innerRolledBack = TestIds.id();
        TransactionTemplate requiresNew = new TransactionTemplate(transactions);
        requiresNew.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);

        tx.executeWithoutResult(status -> {
            recorder.record(owner, NOTE, outer, SyncChangeKind.CREATED, 0);
            requiresNew.executeWithoutResult(nested -> recorder.record(owner, NOTE, inner, SyncChangeKind.CREATED, 0));
            requiresNew.executeWithoutResult(nested -> {
                recorder.record(owner, NOTE, innerRolledBack, SyncChangeKind.CREATED, 0);
                nested.setRollbackOnly();
            });
            status.setRollbackOnly();
        });

        assertThat(feed.changes(owner, 0, null).changes()).extracting(SyncFeedService.ChangeDto::id).containsExactly(inner);
    }

    private static void sleep(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

    private static Map<String, Object> op(String entity, UUID id, String type, Long baseVersion, Map<String, Object> patch, Instant clientTs) {
        Map<String, Object> op = new LinkedHashMap<>();
        op.put("idempotencyKey", UUID.randomUUID());
        op.put("entity", entity);
        op.put("id", id);
        op.put("baseVersion", baseVersion);
        op.put("op", type);
        op.put("patch", patch);
        op.put("clientTs", clientTs);
        return op;
    }

    private ResultActions push(TestUser user, List<Map<String, Object>> operations) throws Exception {
        return mockMvc.perform(
            post("/api/sync/push")
                .with(user.login())
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of("operations", operations)))
        );
    }

    private JsonNode pushOne(TestUser user, Map<String, Object> operation) throws Exception {
        String body = push(user, List.of(operation)).andExpect(status().isOk()).andExpect(jsonPath("$.results.length()").value(1)).andReturn().getResponse().getContentAsString();
        return json.readTree(body).get("results").get(0);
    }

    private JsonNode getJson(TestUser user, org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder request) throws Exception {
        return json.readTree(mockMvc.perform(request.with(user.login())).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }
}

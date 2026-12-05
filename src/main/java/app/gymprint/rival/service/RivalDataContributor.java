package app.gymprint.rival.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.account.service.UserProfileService;
import app.gymprint.rival.domain.RivalProfile;
import app.gymprint.rival.repository.RivalConnectionStore;
import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalReactionStore;
import app.gymprint.rival.repository.RivalReportStore;
import app.gymprint.rival.repository.RivalProfileRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datenvertrag des Kontrahenten-Modus (#115, #116, FA-RIVAL-24): Export des Profils mit Einwilligung und Einstellungen,
 * der Kontrahenten (nur Name und „verbunden seit“), eigener Mitteilungen (#118), eigener Reaktionen (#119) und eigener
 * Meldungen (#120); Mitteilungen und Reaktionen anderer nie (geprüft in {@code RivalPrivacyIT}, #122).
 *
 * <p>Der Import übernimmt nur die Einstellungen und nur, wenn es noch kein Profil gibt: Einwilligung und Modus kommen nie
 * aus einer Datei, sondern nur aus den drei Schritten; Verbindungen entstehen nur persönlich (docs/02 §3.9).
 */
@Component
class RivalDataContributor implements UserDataContributor {

    static final String SECTION = "rival";
    static final String TYPE = "rivalProfile";
    static final String CONNECTION_TYPE = "rivalConnection";
    static final String EVENT_TYPE = "rivalEvent";
    static final String REACTION_TYPE = "rivalReaction";
    static final String REPORT_TYPE = "rivalReport";

    private final RivalProfileRepository profiles;
    private final RivalDataEraser eraser;
    private final SyncChangeRecorder changes;
    private final RivalConnectionStore connections;
    private final UserProfileService accounts;
    private final RivalEventStore rivalEvents;
    private final JsonMapper json;
    private final RivalReactionStore reactions;
    private final RivalReportStore reports;

    RivalDataContributor(
        RivalProfileRepository profiles,
        RivalDataEraser eraser,
        SyncChangeRecorder changes,
        RivalConnectionStore connections,
        UserProfileService accounts,
        RivalEventStore rivalEvents,
        JsonMapper json,
        RivalReactionStore reactions,
        RivalReportStore reports
    ) {
        this.reports = reports;
        this.reactions = reactions;
        this.rivalEvents = rivalEvents;
        this.json = json;
        this.connections = connections;
        this.accounts = accounts;
        this.profiles = profiles;
        this.eraser = eraser;
        this.changes = changes;
    }

    /** Format im Export; Feldnamen wie im Sync-Protokoll. */
    record ProfileRecord(
        Boolean active,
        Boolean shareValues,
        Boolean hideDetails,
        String quietFrom,
        String quietTo,
        Integer consentVersion,
        Instant consentedAt,
        Instant excludedAt,
        Instant excludedUntil
    ) {
        static ProfileRecord of(RivalProfile profile) {
            return new ProfileRecord(
                profile.isActive(),
                profile.isShareValues(),
                profile.isHideDetails(),
                profile.getQuietFrom(),
                profile.getQuietTo(),
                profile.getConsentVersion(),
                profile.getConsentedAt(),
                profile.getExcludedAt(),
                profile.getExcludedUntil()
            );
        }

        /** Nur die Einstellungen, die ein Import übernehmen darf. */
        boolean sameSettings(RivalProfile profile) {
            return (
                Objects.equals(shareValues, profile.isShareValues()) &&
                Objects.equals(hideDetails, profile.isHideDetails()) &&
                Objects.equals(quietFrom, profile.getQuietFrom()) &&
                Objects.equals(quietTo, profile.getQuietTo())
            );
        }
    }

    /** Ein Kontrahent im Export: nur der Name und seit wann (docs/02 §3.9); ein Import stellt keine Verbindung her. */
    record ConnectionRecord(String name, Instant connectedAt) {}

    /**
     * Eine eigene Mitteilung im Export (#118): Anlass, Zeitpunkt, nachgemeldet; beim Start Bezeichnung und Übungszahl,
     * bei Bestleistungen Übung, Art und Wert (leer, wenn Werte nicht geteilt wurden). Nie importiert.
     */
    record EventRecord(String kind, Instant occurredAt, boolean late, String planName, Integer exerciseCount, java.util.List<EventItem> records) {}

    record EventItem(String exerciseName, String kind, Integer reps, java.math.BigDecimal value, String unit) {}

    /** Eine eigene Reaktion im Export (#119): Anlass, Zeitpunkt und der gesendete Text. Nie importiert. */
    record ReactionRecord(String kind, Instant reactedAt, String emoji, String textDe, String textEn) {}

    /**
     * Eine eigene Meldung im Export (#120): wen ({@code null}, wenn das Konto inzwischen gelöscht ist), warum,
     * Beschreibung, ob die Verbindung endete, Stand. Nie importiert.
     */
    record ReportRecord(String reportedName, String reason, String note, boolean ended, String status, Instant createdAt) {}

    @Override
    public int getOrder() {
        return UserDataOrder.RIVAL;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(RivalProfile.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        profiles.findByIdAndOwnerId(ownerId, ownerId).map(ProfileRecord::of).ifPresent(record -> writer.write(TYPE, record));
        for (var connection : connections.listConnected(ownerId)) {
            writer.write(CONNECTION_TYPE, new ConnectionRecord(accounts.get(connection.other(ownerId)).getDisplayName(), connection.connectedAt()));
        }
        for (RivalEventStore.EventRow event : rivalEvents.own(ownerId)) {
            var data = json.readTree(event.data());
            writer.write(
                EVENT_TYPE,
                new EventRecord(
                    event.kind(),
                    event.occurredAt(),
                    event.late(),
                    data.path("planName").isString() ? data.path("planName").asString() : null,
                    data.path("exerciseCount").isNumber() ? data.path("exerciseCount").asInt() : null,
                    rivalEvents
                        .records(event.id())
                        .stream()
                        .map(record -> new EventItem(record.exerciseName(), record.kind(), record.reps(), record.value(), record.unit()))
                        .toList()
                )
            );
        }
        exportReactions(ownerId, writer);
        for (RivalReportStore.ReportRow report : reports.own(ownerId)) {
            writer.write(
                REPORT_TYPE,
                new ReportRecord(report.reportedId() == null ? null : accounts.get(report.reportedId()).getDisplayName(), report.reason(), report.note(), report.ended(), report.status(), report.createdAt())
            );
        }
    }

    private void exportReactions(UUID ownerId, UserDataWriter writer) {
        for (RivalReactionStore.ReactionRow reaction : reactions.own(ownerId)) {
            String kind = rivalEvents.find(reaction.eventId()).map(RivalEventStore.EventRow::kind).orElse(null);
            writer.write(REACTION_TYPE, new ReactionRecord(kind, reaction.reactedAt(), reaction.emoji(), reaction.textDe(), reaction.textEn()));
        }
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        long created = 0;
        long existing = 0;
        long conflicts = 0;
        for (ProfileRecord record : reader.read(TYPE, ProfileRecord.class)) {
            var current = profiles.findByIdAndOwnerId(ownerId, ownerId);
            if (current.isPresent()) {
                if (record.sameSettings(current.get())) {
                    existing++;
                } else {
                    conflicts++;
                }
                continue;
            }
            RivalProfile profile = new RivalProfile(ownerId);
            try {
                profile.changeShareValues(record.shareValues() == null ? RivalProfile.DEFAULT_SHARE_VALUES : record.shareValues());
                profile.changeHideDetails(Boolean.TRUE.equals(record.hideDetails()));
                profile.changeQuietFrom(RivalProfileSyncHandler.time(record.quietFrom()));
                profile.changeQuietTo(RivalProfileSyncHandler.time(record.quietTo()));
            } catch (GymprintException e) {
                conflicts++;
                continue;
            }
            RivalProfile saved = profiles.saveAndFlush(profile);
            changes.record(ownerId, RivalProfileSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            created++;
        }
        return new ImportResult(SECTION, created, existing, conflicts);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        eraser.eraseAccount(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return profiles.countByOwnerId(ownerId) + connections.countConnected(ownerId) + rivalEvents.countOwn(ownerId) + reactions.countOwn(ownerId) + reports.countOwn(ownerId);
    }
}

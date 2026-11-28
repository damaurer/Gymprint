package app.gymprint.profile.service;

import app.gymprint.domain.AbstractEntity;
import app.gymprint.domain.Owned;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.sync.service.EntitySyncHandler;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.sync.service.SyncStatus;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.EnumSet;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;

/**
 * Vorlage der Profil-Handler (#105): Was die Person selbst übernommen hat (nicht verworfene Felder oder Löschen), hebt
 * die Herkunft „aus dem Gespräch“ des Abschnitts auf (E-28). Eine wesentliche Änderung ({@link #essential}) meldet
 * {@link ProfileChanged} in derselben Transaktion (#109, FA-PROG-08), ohne Werte. Das Formular des Erstgesprächs
 * (#112, FA-ONB-16) schickt dieselben Felder mit {@code origin: "form"} im Patch; dann gilt für die Abschnitte die
 * Herkunft „Formular“ statt keiner.
 */
abstract class ProfileEntitySyncHandler<E extends AbstractEntity & Owned> extends EntitySyncHandler<E> {

    private final ProvenanceService provenance;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    ProfileEntitySyncHandler(SyncChangeRecorder changes, Clock clock, SyncProperties properties, ProvenanceService provenance, ApplicationEventPublisher events) {
        super(changes, clock, properties);
        this.provenance = provenance;
        this.events = events;
        this.clock = clock;
    }

    /**
     * Ob die übernommenen Felder ({@code applied}) wesentlich für das Programm sind (Ziel, Erfahrung, Tage, Dauer,
     * Einschränkungen, ausgeschlossene Übungen); Standard nein.
     */
    protected boolean essential(SyncOperation operation, Set<String> applied) {
        return false;
    }

    /** Meldet eine wesentliche Änderung (#109). */
    protected void profileChanged(UUID ownerId) {
        events.publishEvent(new ProfileChanged(ownerId));
    }

    /** Abschnitte, zu denen die Felder gehören. */
    protected abstract Set<ProfileSection> sections(Collection<String> fields);

    /** Kennzeichen im Patch, kein Feld: {@code origin: "form"} aus dem Formular des Erstgesprächs (#112). */
    static final String ORIGIN = "origin";

    static final String ORIGIN_FORM = "form";

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation request) {
        boolean form = request.patch() != null && ORIGIN_FORM.equals(request.patch().get(ORIGIN));
        SyncOperation operation = withoutOrigin(request);
        SyncOutcome outcome = super.apply(ownerId, operation);
        if (outcome.status() == SyncStatus.APPLIED) {
            Set<String> applied = new HashSet<>(operation.op() == SyncOperationType.DELETE ? fields() : operation.patchOrEmpty().keySet());
            applied.removeAll(outcome.discardedFields());
            Set<ProfileSection> sections = applied.isEmpty() ? EnumSet.noneOf(ProfileSection.class) : sections(applied);
            if (!sections.isEmpty() && form) {
                sections.forEach(section -> provenance.record(ownerId, section, ORIGIN_FORM, now(), null, null));
            } else if (!sections.isEmpty()) {
                provenance.editedByPerson(ownerId, sections);
            }
            if (!applied.isEmpty() && essential(operation, applied)) {
                profileChanged(ownerId);
            }
        }
        return outcome;
    }

    private Instant now() {
        return clock.instant();
    }

    private static SyncOperation withoutOrigin(SyncOperation operation) {
        if (operation.patch() == null || !operation.patch().containsKey(ORIGIN)) {
            return operation;
        }
        Map<String, Object> patch = new LinkedHashMap<>(operation.patch());
        patch.remove(ORIGIN);
        Map<String, Instant> fieldClock = operation.fieldClock() == null ? null : new LinkedHashMap<>(operation.fieldClock());
        if (fieldClock != null) {
            fieldClock.remove(ORIGIN);
        }
        return new SyncOperation(operation.idempotencyKey(), operation.entity(), operation.id(), operation.baseVersion(), operation.op(), patch, fieldClock, operation.clientTs());
    }
}

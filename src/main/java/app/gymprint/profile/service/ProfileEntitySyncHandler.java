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
import java.util.Collection;
import java.util.EnumSet;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;

/**
 * Vorlage der Profil-Handler (#105): Was die Person selbst übernommen hat (nicht verworfene Felder oder Löschen), hebt
 * die Herkunft „aus dem Gespräch“ des Abschnitts auf (E-28).
 */
abstract class ProfileEntitySyncHandler<E extends AbstractEntity & Owned> extends EntitySyncHandler<E> {

    private final ProvenanceService provenance;

    ProfileEntitySyncHandler(SyncChangeRecorder changes, Clock clock, SyncProperties properties, ProvenanceService provenance) {
        super(changes, clock, properties);
        this.provenance = provenance;
    }

    /** Abschnitte, zu denen die Felder gehören. */
    protected abstract Set<ProfileSection> sections(Collection<String> fields);

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        SyncOutcome outcome = super.apply(ownerId, operation);
        if (outcome.status() == SyncStatus.APPLIED) {
            Set<String> applied = new HashSet<>(operation.op() == SyncOperationType.DELETE ? fields() : operation.patchOrEmpty().keySet());
            applied.removeAll(outcome.discardedFields());
            Set<ProfileSection> sections = applied.isEmpty() ? EnumSet.noneOf(ProfileSection.class) : sections(applied);
            if (!sections.isEmpty()) {
                provenance.editedByPerson(ownerId, sections);
            }
        }
        return outcome;
    }
}

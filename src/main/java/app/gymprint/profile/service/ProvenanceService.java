package app.gymprint.profile.service;

import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.domain.SettingProvenance;
import app.gymprint.profile.repository.SettingProvenanceRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Instant;
import java.util.Collection;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Herkunft je Abschnitt (#105, E-28): schreibt nur der Server und meldet jede Änderung der Änderungsfolge
 * ({@link SettingProvenanceSyncHandler#ENTITY}). Ändert die Person einen Abschnitt selbst, entfällt die Herkunft.
 */
@Component
class ProvenanceService {

    private final SettingProvenanceRepository provenances;
    private final SyncChangeRecorder changes;

    ProvenanceService(SettingProvenanceRepository provenances, SyncChangeRecorder changes) {
        this.provenances = provenances;
        this.changes = changes;
    }

    void record(UUID ownerId, ProfileSection section, String origin, Instant at, String quote, UUID conversationId) {
        SettingProvenance provenance = provenances
            .findByOwnerIdAndSection(ownerId, section.wire())
            .orElseGet(() -> new SettingProvenance(UUID.randomUUID(), ownerId, section.wire()));
        boolean created = provenance.isNew();
        provenance.record(origin, at, shortened(quote), conversationId);
        SettingProvenance saved = provenances.saveAndFlush(provenance);
        changes.record(ownerId, SettingProvenanceSyncHandler.ENTITY, saved.getId(), created ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, saved.getVersion());
    }

    /** Zitat ohne Rand, höchstens {@link ProfileValues#MAX_NOTE} Zeichen; leer = keines. */
    static String shortened(String quote) {
        if (quote == null || quote.isBlank()) {
            return null;
        }
        String stripped = quote.strip();
        return stripped.length() <= ProfileValues.MAX_NOTE ? stripped : stripped.substring(0, ProfileValues.MAX_NOTE - 1) + "…";
    }

    /** Die Person hat die Abschnitte selbst geändert: Kennzeichen „aus dem Gespräch“ entfällt. */
    void editedByPerson(UUID ownerId, Collection<ProfileSection> sections) {
        for (ProfileSection section : sections) {
            provenances
                .findByOwnerIdAndSection(ownerId, section.wire())
                .ifPresent(provenance -> {
                    provenances.deleteByIdAndOwnerId(provenance.getId(), ownerId);
                    changes.record(ownerId, SettingProvenanceSyncHandler.ENTITY, provenance.getId(), SyncChangeKind.DELETED, provenance.getVersion() + 1);
                });
        }
    }

    /** Widerruf: Zitate zu Gesundheitsangaben werden geschwärzt (docs/03 B8). */
    void redactHealthQuotes(UUID ownerId) {
        for (SettingProvenance provenance : provenances.findAllByOwnerIdOrderBySectionAsc(ownerId)) {
            if (provenance.getQuote() != null && ProfileSection.valueOf(provenance.getSection().toUpperCase(java.util.Locale.ROOT)).health()) {
                provenance.redactQuote();
                SettingProvenance saved = provenances.saveAndFlush(provenance);
                changes.record(ownerId, SettingProvenanceSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            }
        }
    }
}

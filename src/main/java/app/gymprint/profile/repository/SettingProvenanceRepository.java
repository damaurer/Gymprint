package app.gymprint.profile.repository;

import app.gymprint.profile.domain.SettingProvenance;
import app.gymprint.repository.OwnedRepository;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/** Herkunft je Abschnitt (#105, E-28). */
public interface SettingProvenanceRepository extends OwnedRepository<SettingProvenance> {
    Optional<SettingProvenance> findByOwnerIdAndSection(UUID ownerId, String section);

    List<SettingProvenance> findAllByOwnerIdOrderBySectionAsc(UUID ownerId);
}

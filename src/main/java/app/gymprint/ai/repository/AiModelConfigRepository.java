package app.gymprint.ai.repository;

import app.gymprint.ai.domain.AiModelConfig;
import app.gymprint.ai.domain.AiPurpose;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/** Modellkonfigurationen (#96); global, keine Personendaten, nur die Methoden, die das Modul braucht. */
public interface AiModelConfigRepository extends Repository<AiModelConfig, UUID> {
    AiModelConfig save(AiModelConfig config);

    Optional<AiModelConfig> findById(UUID id);

    void delete(AiModelConfig config);

    Optional<AiModelConfig> findByPurposeAndActiveTrue(AiPurpose purpose);

    List<AiModelConfig> findAllByOrderByPurposeAscCreatedAtAsc();
}

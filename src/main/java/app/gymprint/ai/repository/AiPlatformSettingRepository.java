package app.gymprint.ai.repository;

import app.gymprint.ai.domain.AiPlatformSetting;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/** Globale Einstellung der KI-Plattform (#96), eine Zeile ({@link AiPlatformSetting#ID}). */
public interface AiPlatformSettingRepository extends Repository<AiPlatformSetting, UUID> {
    Optional<AiPlatformSetting> findById(UUID id);

    AiPlatformSetting save(AiPlatformSetting setting);
}

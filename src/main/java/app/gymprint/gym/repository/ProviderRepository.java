package app.gymprint.gym.repository;

import app.gymprint.gym.domain.Provider;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/** Anbieter (#80), global; Suche in {@link GymStore}. */
public interface ProviderRepository extends Repository<Provider, UUID> {
    Provider saveAndFlush(Provider provider);

    Optional<Provider> findById(UUID id);
}

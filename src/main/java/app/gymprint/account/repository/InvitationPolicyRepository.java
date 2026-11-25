package app.gymprint.account.repository;

import app.gymprint.account.domain.InvitationPolicy;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

/** Einstellungen für Einladungen; höchstens eine Zeile mit {@link InvitationPolicy#ID}. */
public interface InvitationPolicyRepository extends Repository<InvitationPolicy, UUID> {
    Optional<InvitationPolicy> findById(UUID id);

    InvitationPolicy saveAndFlush(InvitationPolicy policy);
}

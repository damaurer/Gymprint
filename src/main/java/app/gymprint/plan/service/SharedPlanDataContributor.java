package app.gymprint.plan.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.plan.domain.SharedPlan;
import app.gymprint.plan.repository.SharedPlanRepository;
import java.time.Instant;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datenvertrag der geteilten Pläne (#62): Export der eigenen Links mit Momentaufnahme, ohne die Prüfsumme des Tokens
 * (sie taugt außerhalb des Servers zu nichts). Kein Import: Ein Link entsteht mit dem Token auf dem Gerät, und eine
 * eingelesene Datei hat keins. Bei der Kontolöschung werden alle Links gelöscht, vor den Plänen.
 */
@Component
class SharedPlanDataContributor implements UserDataContributor {

    static final String SECTION = "sharedPlans";
    static final String TYPE = "sharedPlan";

    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};

    private final SharedPlanRepository shares;
    private final JsonMapper json;

    SharedPlanDataContributor(SharedPlanRepository shares, JsonMapper json) {
        this.shares = shares;
        this.json = json;
    }

    record SharedPlanRecord(UUID id, UUID planId, String note, Instant expiresAt, boolean revoked, Instant createdAt, Map<String, Object> snapshot) {}

    @Override
    public int getOrder() {
        return UserDataOrder.SHARED_PLANS;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(SharedPlan.class);
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        shares
            .findAllByOwnerIdOrderByIdAsc(ownerId)
            .forEach(share ->
                writer.write(
                    TYPE,
                    new SharedPlanRecord(
                        share.getId(),
                        share.getPlanId(),
                        share.getNote(),
                        share.getExpiresAt(),
                        share.isRevoked(),
                        share.getCreatedAt(),
                        json.readValue(share.getSnapshot(), MAP)
                    )
                )
            );
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        return ImportResult.empty(SECTION);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        shares.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return shares.countByOwnerId(ownerId);
    }
}

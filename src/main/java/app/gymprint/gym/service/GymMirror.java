package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymMemberRepository;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.repository.UserGymPreferenceRepository;
import app.gymprint.sync.service.SyncScopeProvider;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * Spiegelungsumfang der Gyms einer Person (#80, docs/02 §3.6 „Öffentliche Gyms“, ADR 0053): festes Gym, alle Standorte
 * des Anbieters, Favoriten und die zuletzt genutzten Standorte, dazu eigene und mitgenutzte Homegyms (#89). Nur lesbare Gyms.
 * Daraus entstehen die Bereiche {@code gym:<id>} für {@code GET /api/sync/changes} und die Gyms der Erstbefüllung.
 */
@Component
public class GymMirror implements SyncScopeProvider {

    private final UserGymPreferenceRepository preferences;
    private final GymStore store;
    private final GymAccessPolicy policy;
    private final GymRepository gyms;
    private final GymMemberRepository members;

    public GymMirror(
        UserGymPreferenceRepository preferences,
        GymStore store,
        GymAccessPolicy policy,
        GymRepository gyms,
        GymMemberRepository members
    ) {
        this.preferences = preferences;
        this.store = store;
        this.policy = policy;
        this.gyms = gyms;
        this.members = members;
    }

    /** IDs der gespiegelten Gyms, sortiert; eigene Transaktion, weil auch der Spiegel-Endpunkt sie liest (#82). */
    @Transactional(readOnly = true)
    public Set<UUID> gymIds(UUID ownerId) {
        Set<UUID> ids = new TreeSet<>();
        preferences
            .findByIdAndOwnerId(ownerId, ownerId)
            .ifPresent(preference -> {
                if (preference.getHomeGymId() != null) {
                    ids.add(preference.getHomeGymId());
                }
                if (preference.getProviderId() != null) {
                    ids.addAll(store.idsOfProvider(policy.listedFor(ownerId), preference.getProviderId()));
                }
                ids.addAll(preference.getFavorites());
                ids.addAll(preference.getLastUsed().values());
            });
        // Eigene und mitgenutzte Homegyms (#89)
        ids.addAll(gyms.findHomeIds(ownerId));
        members.findAllByOwnerIdOrderByIdAsc(ownerId).forEach(member -> ids.add(member.getGymId()));
        // Nur, was die Person (noch) lesen darf
        return store.findAll(policy.visibleTo(ownerId), ids).stream().map(GymStore.GymRow::id).collect(Collectors.toCollection(TreeSet::new));
    }

    @Override
    public Set<String> scopes(UUID ownerId) {
        return gymIds(ownerId).stream().map(GymService::scope).collect(Collectors.toCollection(TreeSet::new));
    }
}

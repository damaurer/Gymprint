package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.service.EquipmentDtos.BatchItemResultDto;
import app.gymprint.gym.service.EquipmentDtos.BatchResultDto;
import app.gymprint.gym.service.EquipmentDtos.GymEquipmentDto;
import app.gymprint.gym.service.EquipmentInput.EquipmentChange;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;

/**
 * Sammelpflege (#83, docs/02 §3.7.11): eine Liste aus Übernehmen, Anzahl, Bereich, Bestätigen, Entfernen und Melden in
 * einem Aufruf. Jeder Eintrag läuft in einer eigenen Transaktion über {@link GymEquipmentService#apply}; ein Fehler
 * betrifft nur seinen Eintrag, die Antwort nennt je Eintrag Erfolg oder Grund ({@code errorKey}). Offline gehen dieselben
 * Einträge als Gemeinschaftsoperationen auf {@code gym-equipment} durch die Warteschlange.
 */
@Service
public class GymEquipmentBatch {

    public static final int MAX_ITEMS = 100;

    private final GymEquipmentService service;
    private final GymStore gyms;
    private final GymAccessPolicy policy;

    public GymEquipmentBatch(GymEquipmentService service, GymStore gyms, GymAccessPolicy policy) {
        this.service = service;
        this.gyms = gyms;
        this.policy = policy;
    }

    public BatchResultDto apply(UUID viewer, UUID gymId, List<Map<String, Object>> items) {
        if (items == null || items.isEmpty() || items.size() > MAX_ITEMS) {
            throw GymErrors.invalid();
        }
        if (gyms.find(policy.visibleTo(viewer), gymId).isEmpty()) {
            throw new NotFoundException();
        }
        List<BatchItemResultDto> results = new ArrayList<>();
        for (int index = 0; index < items.size(); index++) {
            Map<String, Object> item = items.get(index);
            UUID id = null;
            try {
                EquipmentChange change = EquipmentInput.equipment(item == null ? Map.of() : item, null, null);
                id = change.id();
                GymEquipmentDto applied = service.apply(viewer, gymId, change);
                results.add(new BatchItemResultDto(index, applied.id(), "applied", null, applied));
            } catch (GymprintException failed) {
                results.add(new BatchItemResultDto(index, id, "failed", failed.getErrorKey(), null));
            } catch (OptimisticLockingFailureException concurrent) {
                results.add(new BatchItemResultDto(index, id, "failed", "error.conflict", null));
            }
        }
        return new BatchResultDto(results);
    }
}

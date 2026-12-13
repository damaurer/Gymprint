package app.gymprint.gym.service;

import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.GymEquipment;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Antworten der Geräte-Endpunkte (#83). „Angelegt von“, Meldende und Bestätigende stehen in keiner davon. */
public final class EquipmentDtos {

    private EquipmentDtos() {}

    /** Art eines Geräts mit den passenden Equipment-Werten der Bibliothek (Vorsortierung, FA-GYM-33). */
    /**
     * Art mit den pflegbaren Angaben (#90, FA-ADM-07): Equipment-Werte der Bibliothek für die Vorsortierung,
     * Gewichtsart und Standardbereich als Vorgabe beim Erfassen. {@code version} für das Ändern in der Administration.
     */
    public record EquipmentTypeDto(
        String id,
        String nameDe,
        String nameEn,
        List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        long version
    ) {}

    public record AdjustmentDto(String name, String steps) {}

    /** Übung am Gerät; {@code origin} im MVP immer {@code member}. */
    public record ModelExerciseDto(UUID exerciseId, String origin) {}

    /**
     * Gerätedatensatz, in Suche und Detail gleich, damit die Auswahl alles übernehmen kann (FA-GYM-08). {@code origin}
     * und {@code updatedAt} sind „Herkunft und Stand der Daten“ (FA-HERST-07: „von Mitgliedern erfasst“).
     * {@code exercisesMissing}: ohne Übungen, zählt nicht für die Ausführbarkeit. {@code gymCount}: in so vielen Gyms;
     * {@code sameProvider}: in einem Gym desselben Anbieters wie das angefragte Gym.
     */
    public record EquipmentModelDto(
        UUID id,
        long version,
        String name,
        String typeId,
        String manufacturerText,
        String modelText,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        String status,
        String origin,
        String reviewStatus,
        List<AdjustmentDto> adjustments,
        List<ModelExerciseDto> exercises,
        int exerciseCount,
        boolean exercisesMissing,
        int gymCount,
        boolean sameProvider,
        Instant updatedAt,
        String deviceTypeId,
        UUID manufacturerId,
        UUID sourceId,
        java.time.LocalDate sourceAsOf
    ) {
        static EquipmentModelDto of(EquipmentModel model, int gymCount, boolean sameProvider) {
            return new EquipmentModelDto(
                model.getId(),
                model.getVersion(),
                model.getName(),
                model.getType().id(),
                model.getManufacturerText(),
                model.getModelText(),
                model.getWeightKind() == null ? null : model.getWeightKind().wire(),
                model.getWeightMin(),
                model.getWeightMax(),
                model.getWeightStep(),
                model.getStatus().wire(),
                model.getOrigin().wire(),
                model.getReviewStatus().wire(),
                model.getAdjustments().stream().map(a -> new AdjustmentDto(a.name(), a.steps())).toList(),
                model.getExercises().stream().map(e -> new ModelExerciseDto(e.getExerciseId(), e.getOrigin())).toList(),
                model.getExercises().size(),
                model.exercisesMissing(),
                gymCount,
                sameProvider,
                model.getUpdatedAt(),
                model.getDeviceTypeId(),
                model.getManufacturerId(),
                model.getSourceId(),
                model.getSourceAsOf()
            );
        }

        /** Stand für die Warteschlange ({@code equipment-model}). */
        Map<String, Object> state() {
            Map<String, Object> state = new LinkedHashMap<>();
            state.put("id", id);
            state.put("version", version);
            state.put("name", name);
            state.put("typeId", typeId);
            state.put("manufacturerText", manufacturerText);
            state.put("modelText", modelText);
            state.put("weightKind", weightKind);
            state.put("weightMin", weightMin);
            state.put("weightMax", weightMax);
            state.put("weightStep", weightStep);
            state.put("status", status);
            state.put("origin", origin);
            state.put("reviewStatus", reviewStatus);
            state.put("adjustments", adjustments);
            state.put("exerciseIds", exercises.stream().map(ModelExerciseDto::exerciseId).toList());
            state.put("exercisesMissing", exercisesMissing);
            state.put("updatedAt", updatedAt);
            state.put("deviceTypeId", deviceTypeId);
            state.put("sourceId", sourceId);
            state.put("sourceAsOf", sourceAsOf);
            return state;
        }
    }

    public record EquipmentModelPageDto(List<EquipmentModelDto> items, int page, int size) {}

    /**
     * Ergebnis von Erfassen und Ergänzen. {@code proposedExerciseIds}: eigene Übungen, die dabei automatisch für alle
     * vorgeschlagen wurden (FA-EXER-10); der Client weist darauf hin.
     */
    public record ModelChangeDto(EquipmentModelDto model, List<UUID> proposedExerciseIds) {}

    /**
     * Gerät im Gym mit den Angaben seines Datensatzes, so wie Client und Spiegel es sehen. {@code status} ist der Status
     * für die anfragende Person: ihre offene Meldung ({@code ownReport}) geht dem wirksamen Status
     * ({@code effectiveStatus}) vor. {@code unverified}: noch nie bestätigt (z. B. aus einer Kopie); {@code stale}: seit
     * über 90 Tagen nicht bestätigt (FA-GYM-12, beim Lesen berechnet); beides zeigt der Client als „ungeprüft“.
     * {@code pendingStatus}: offene, noch nicht für alle wirksame Meldung (zuletzt gemeldeter Status) mit
     * {@code pendingEffectiveAt} (wirksam für alle ab, falls niemand widerspricht) und {@code pendingByOthers} (nicht
     * nur die eigene Meldung, #87). Wer gemeldet hat, steht nie in der Antwort.
     */
    public record GymEquipmentDto(
        UUID id,
        long version,
        UUID gymId,
        UUID modelId,
        String name,
        String typeId,
        String manufacturerText,
        String modelText,
        String weightKind,
        String origin,
        String reviewStatus,
        Instant modelUpdatedAt,
        List<UUID> exerciseIds,
        boolean exercisesMissing,
        List<AdjustmentDto> adjustments,
        int quantity,
        String area,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep,
        boolean weightMinCustom,
        boolean weightMaxCustom,
        boolean weightStepCustom,
        String status,
        String effectiveStatus,
        String ownReport,
        Instant statusChangedAt,
        Instant lastConfirmedAt,
        boolean unverified,
        boolean stale,
        String pendingStatus,
        Instant pendingEffectiveAt,
        boolean pendingByOthers,
        Instant updatedAt,
        String deviceTypeId,
        UUID sourceId,
        java.time.LocalDate sourceAsOf,
        boolean removable,
        boolean removalVoter,
        int removalVotes,
        int removalVotesNeeded
    ) {
        /** Offener Stand der Meldungen für die Antwort (#87); {@code NONE} ohne offene Meldung. */
        record Pending(String status, Instant effectiveAt, boolean byOthers) {
            static final Pending NONE = new Pending(null, null, false);
        }

        /**
         * Entfernen für die Person (ADR 0119): {@code removable} = sofort (selbst hinzugefügt oder nie bestätigt),
         * {@code voter} = ihre Stimme zählt (festes Gym oder Favorit), {@code votes} von {@code needed} Stimmen offen.
         */
        record Removal(boolean removable, boolean voter, int votes, int needed) {}

        static GymEquipmentDto of(GymEquipment equipment, EquipmentModel model, String ownReport, boolean stale, Pending pending, Removal removal) {
            String effective = equipment.getStatus().wire();
            return new GymEquipmentDto(
                equipment.getId(),
                equipment.getVersion(),
                equipment.getGymId(),
                model.getId(),
                model.getName(),
                model.getType().id(),
                model.getManufacturerText(),
                model.getModelText(),
                model.getWeightKind() == null ? null : model.getWeightKind().wire(),
                model.getOrigin().wire(),
                model.getReviewStatus().wire(),
                model.getUpdatedAt(),
                model.getExercises().stream().map(EquipmentModel.ModelExercise::getExerciseId).toList(),
                model.exercisesMissing(),
                model.getAdjustments().stream().map(a -> new AdjustmentDto(a.name(), a.steps())).toList(),
                equipment.getQuantity(),
                equipment.getArea(),
                equipment.getWeightMin(),
                equipment.getWeightMax(),
                equipment.getWeightStep(),
                equipment.isWeightMinCustom(),
                equipment.isWeightMaxCustom(),
                equipment.isWeightStepCustom(),
                ownReport != null && !"removed".equals(effective) ? ownReport : effective,
                effective,
                ownReport,
                equipment.getStatusChangedAt(),
                equipment.getLastConfirmedAt(),
                equipment.isUnverified(),
                stale,
                pending.status(),
                pending.effectiveAt(),
                pending.byOthers(),
                equipment.getUpdatedAt(),
                model.getDeviceTypeId(),
                model.getSourceId(),
                model.getSourceAsOf(),
                removal.removable(),
                removal.voter(),
                removal.votes(),
                removal.needed()
            );
        }

        /** Stand für die Synchronisation ({@code gym-equipment}), Felder wie die Antwort. */
        Map<String, Object> state() {
            Map<String, Object> state = new LinkedHashMap<>();
            state.put("id", id);
            state.put("version", version);
            state.put("gymId", gymId);
            state.put("modelId", modelId);
            state.put("name", name);
            state.put("typeId", typeId);
            state.put("manufacturerText", manufacturerText);
            state.put("modelText", modelText);
            state.put("weightKind", weightKind);
            state.put("origin", origin);
            state.put("reviewStatus", reviewStatus);
            state.put("modelUpdatedAt", modelUpdatedAt);
            state.put("exerciseIds", exerciseIds);
            state.put("exercisesMissing", exercisesMissing);
            state.put("adjustments", adjustments);
            state.put("quantity", quantity);
            state.put("area", area);
            state.put("weightMin", weightMin);
            state.put("weightMax", weightMax);
            state.put("weightStep", weightStep);
            state.put("weightMinCustom", weightMinCustom);
            state.put("weightMaxCustom", weightMaxCustom);
            state.put("weightStepCustom", weightStepCustom);
            state.put("status", status);
            state.put("effectiveStatus", effectiveStatus);
            state.put("ownReport", ownReport);
            state.put("statusChangedAt", statusChangedAt);
            state.put("lastConfirmedAt", lastConfirmedAt);
            state.put("unverified", unverified);
            state.put("stale", stale);
            state.put("pendingStatus", pendingStatus);
            state.put("pendingEffectiveAt", pendingEffectiveAt);
            state.put("pendingByOthers", pendingByOthers);
            state.put("updatedAt", updatedAt);
            state.put("deviceTypeId", deviceTypeId);
            state.put("sourceId", sourceId);
            state.put("sourceAsOf", sourceAsOf);
            state.put("removable", removable);
            state.put("removalVoter", removalVoter);
            state.put("removalVotes", removalVotes);
            state.put("removalVotesNeeded", removalVotesNeeded);
            return state;
        }
    }

    /** Geräte eines Bereichs; {@code area} leer = ohne Bereich (steht zuletzt). */
    public record AreaDto(String area, List<GymEquipmentDto> items) {}

    /** Bestand eines Gyms nach Bereichen (FA-GYM-03). */
    public record GymEquipmentListDto(UUID gymId, List<AreaDto> areas) {}

    /**
     * Ergebnis eines Eintrags der Sammelpflege: {@code applied} mit dem neuen Stand oder {@code failed} mit
     * {@code errorKey} (z. B. {@code error.gym.dailyLimit}, {@code error.notFound}).
     */
    public record BatchItemResultDto(int index, UUID id, String status, String errorKey, GymEquipmentDto equipment) {}

    public record BatchResultDto(List<BatchItemResultDto> results) {}

    /** Ergebnis einer Kopie: übernommene Geräte, alle „ungeprüft“. */
    public record CopyResultDto(int copied, GymEquipmentListDto equipment) {}
}

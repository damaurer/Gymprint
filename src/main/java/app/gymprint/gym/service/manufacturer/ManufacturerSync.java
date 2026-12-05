package app.gymprint.gym.service.manufacturer;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.LibraryMatcher;
import app.gymprint.gym.domain.EquipmentModel;
import app.gymprint.gym.domain.EquipmentType;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.repository.EquipmentCatalogStore;
import app.gymprint.gym.repository.ManufacturerSourceStore;
import app.gymprint.gym.repository.ManufacturerSourceStore.Counts;
import app.gymprint.gym.repository.ManufacturerSourceStore.ModelRow;
import app.gymprint.gym.repository.ManufacturerSourceStore.ModelValues;
import app.gymprint.gym.repository.ManufacturerSourceStore.PropagatedEquipment;
import app.gymprint.gym.repository.ManufacturerSourceStore.SourceRow;
import app.gymprint.gym.service.GymChangeService;
import app.gymprint.gym.service.GymEquipmentService;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.GymService;
import app.gymprint.gym.service.catalog.DeviceTypeMatcher;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Abgleich der Datensätze einer Quelle mit den Gerätedatensätzen (#133, FA-HERST-03 bis FA-HERST-05, FR-19, ADR 0105).
 *
 * <ul>
 *   <li><b>Zuordnung:</b> über die externe ID der Quelle, sonst über Hersteller und Artikelnummer (Datensätze ohne
 *       Quelle, etwa nach einer beendeten). Neu wird angelegt, Geändertes aktualisiert, beim Gesamtvergleich Fehlendes als
 *       „eingestellt“ markiert und nie gelöscht.
 *   <li><b>Gerätetyp:</b> der Text des Herstellers muss einem Namen oder Synonym eines aktiven Typs genau entsprechen
 *       (nach {@link GymSearchText}). Sonst wird ein neues Modell gesperrt ({@code catalog_hold}) und ein Prüfpunkt
 *       {@code unknown-type} mit Vorschlag aus dem {@link DeviceTypeMatcher}; es wirkt erst nach der Freigabe.
 *   <li><b>Übungen:</b> eindeutiger Name oder Aliasname der Bibliothek ({@link LibraryMatcher}) wird übernommen (nur
 *       hinzufügen), alles andere wird Prüfpunkt {@code uncertain-exercise}.
 *   <li><b>Mitgliederdatensätze:</b> ähnliche Datensätze der Mitglieder mit gleichem Hersteller werden Prüfpunkt
 *       {@code manufacturer-duplicate}; nach Freigabe hängen ihre Gym-Geräte auf das Herstellermodell um.
 *   <li><b>Weitergabe:</b> geänderte Werte gehen an alle Gym-Geräte, deren Wert nicht als abweichend markiert ist;
 *       Verlauf als „Herstellerdaten“ ohne Person, danach Neuberechnung der Ausführbarkeit und über
 *       {@code GymExecutabilityChanged} die entprellten Programmvorschläge (#109).
 * </ul>
 *
 * Im Probelauf ({@code trial}) läuft alles bis auf die Weitergabe an die Gyms; der Aufrufer rollt die Transaktion zurück.
 * Die Vorschau nennt Zählungen, Beispiele (Modellnamen) und die Wirkung als Zahl.
 */
@Component
public class ManufacturerSync {

    static final int SAMPLES = 10;
    private static final JsonMapper JSON = JsonMapper.builder().build();

    private final ManufacturerSourceStore store;
    private final EquipmentCatalogStore catalog;
    private final ExerciseService exercises;
    private final GymChangeService history;
    private final GymExecutability executability;
    private final SyncChangeRecorder changes;
    private final double duplicateThreshold;

    public ManufacturerSync(
        ManufacturerSourceStore store,
        EquipmentCatalogStore catalog,
        ExerciseService exercises,
        GymChangeService history,
        GymExecutability executability,
        SyncChangeRecorder changes,
        @Value("${gymprint.gym.manufacturer-sync.duplicate-threshold:0.5}") double duplicateThreshold
    ) {
        this.store = store;
        this.catalog = catalog;
        this.exercises = exercises;
        this.history = history;
        this.executability = executability;
        this.changes = changes;
        this.duplicateThreshold = duplicateThreshold;
    }

    /** Ergebnis eines Abgleichs: Zähler, Beispiele je Art und Wirkung (Gyms, Gym-Geräte mit neuem Wert). */
    public record Outcome(Counts counts, Map<String, List<String>> samples, List<ManufacturerAdapter.RowError> rowErrors, long gyms, long equipment) {
        public String status() {
            return counts.errors() > 0 ? "partial" : "success";
        }

        /** Vorschau als JSON für {@code catalog_sync_run.preview}: nur Modellnamen, Zeilennummern und Fehlerschlüssel. */
        public String previewJson() {
            Map<String, Object> preview = new LinkedHashMap<>();
            preview.put("samples", samples);
            preview.put("rowErrors", rowErrors.stream().limit(50).map(error -> Map.of("row", error.row(), "reason", error.reason())).toList());
            preview.put("gyms", gyms);
            preview.put("equipment", equipment);
            return JSON.writeValueAsString(preview);
        }
    }

    @Transactional(propagation = Propagation.MANDATORY)
    public Outcome apply(SourceRow source, ManufacturerAdapter.Result input, LocalDate asOf, boolean trial, Instant now) {
        EquipmentCatalogStore.ManufacturerRow manufacturer = catalog.manufacturer(source.manufacturerId()).orElseThrow();
        Types types = types();
        LibraryMatcher library = exercises.libraryMatcher();
        Set<String> manufacturerKeys = new LinkedHashSet<>();
        manufacturerKeys.add(GymSearchText.normalize(manufacturer.name()));
        for (String alias : JSON.readValue(manufacturer.aliases() == null ? "[]" : manufacturer.aliases(), String[].class)) {
            manufacturerKeys.add(GymSearchText.normalize(alias));
        }
        manufacturerKeys.remove("");

        Map<String, ModelRow> existing = store.modelsOfSource(source.id());
        Map<String, ModelRow> byArticle = store.modelsByArticle(source.manufacturerId());
        Map<String, List<String>> samples = new LinkedHashMap<>();
        Set<String> seen = new HashSet<>();
        Set<UUID> changed = new LinkedHashSet<>();
        Set<UUID> dueGyms = new LinkedHashSet<>();
        int created = 0;
        int updated = 0;
        int review = 0;
        long following = 0;

        for (ManufacturerRecord record : input.records()) {
            seen.add(record.externalId());
            EquipmentCatalogStore.TypeRow type = types.exact(record.typeHint());
            List<UUID> matched = new ArrayList<>();
            List<String> uncertain = new ArrayList<>();
            for (String text : record.exercises()) {
                library.byNames(List.of(text)).ifPresentOrElse(match -> matched.add(match.id()), () -> uncertain.add(text));
            }
            ModelRow match = existing.get(record.externalId());
            if (match == null && record.articleNumber() != null) {
                match = byArticle.get(record.articleNumber());
            }
            final ModelRow found = match;
            if (found == null) {
                UUID id = UUID.randomUUID();
                boolean hold = type == null;
                String typeId = hold ? EquipmentType.OTHER.id() : type.kindId();
                store.insertModel(id, source.manufacturerId(), source.id(), values(record, typeId, type == null ? null : type.id(), manufacturer.name()), hold, asOf, now);
                store.replaceAdjustments(id, record.adjustments());
                matched.forEach(exercise -> store.addExercise(id, exercise, now));
                if (hold && store.insertUnknownType(id, types.suggest(record), source.id(), record.typeHint(), now)) {
                    review++;
                }
                for (String text : uncertain) {
                    if (store.insertUncertainExercise(id, text, null, source.id(), now)) {
                        review++;
                    }
                }
                if (!hold) {
                    String searchName = GymSearchText.normalize(record.modelName());
                    for (UUID member : store.memberDuplicates(source.manufacturerId(), manufacturerKeys, typeId, searchName, duplicateThreshold, 5)) {
                        if (store.insertManufacturerDuplicate(member, id, source.id(), now)) {
                            review++;
                        }
                    }
                }
                created++;
                sample(samples, "created", record.modelName());
                continue;
            }
            ModelValues values = values(record, found.typeId(), type == null ? null : type.id(), manufacturer.name());
            boolean fieldsChanged = differs(found, values, record);
            List<UUID> added = matched.stream().filter(exercise -> !found.exercises().contains(exercise)).distinct().toList();
            if (found.deviceTypeId() == null && type == null && !found.hold() && store.insertUnknownType(found.id(), types.suggest(record), source.id(), record.typeHint(), now)) {
                review++;
            }
            for (String text : uncertain) {
                if (store.insertUncertainExercise(found.id(), text, null, source.id(), now)) {
                    review++;
                }
            }
            if (!fieldsChanged && added.isEmpty() && Objects.equals(found.sourceId(), source.id())) {
                continue;
            }
            store.updateModel(found.id(), source.id(), values, asOf, now);
            if (!found.adjustments().equals(record.adjustments())) {
                store.replaceAdjustments(found.id(), record.adjustments());
            }
            added.forEach(exercise -> store.addExercise(found.id(), exercise, now));
            if (fieldsChanged || !added.isEmpty()) {
                updated++;
                changed.add(found.id());
                sample(samples, "updated", record.modelName());
            }
            if (trial) {
                following += store.equipmentFollowing(found.id(), values.weightMin(), values.weightMax(), values.weightStep());
            } else if (!found.hold()) {
                dueGyms.addAll(propagate(found, values, !added.isEmpty(), now));
            }
        }

        List<UUID> discontinued = store.discontinueMissing(source.id(), seen, asOf, now);
        for (UUID id : discontinued) {
            existing.values().stream().filter(row -> row.id().equals(id)).findFirst().ifPresent(row -> sample(samples, "discontinued", row.name()));
        }
        long gyms = store.gymsWith(changed);
        if (!trial) {
            executability.markDue(dueGyms);
        }
        Counts counts = new Counts(created, updated, discontinued.size(), review, input.errors().size());
        return new Outcome(counts, samples, input.errors(), gyms, trial ? following : 0);
    }

    /**
     * Gibt den geänderten Datensatz an seine Gym-Geräte weiter und schreibt je Gerät mit sichtbarer Änderung einen
     * Eintrag „Herstellerdaten“ in den Verlauf (ohne Person). Liefert die Gyms, die neu rechnen.
     */
    private Set<UUID> propagate(ModelRow before, ModelValues after, boolean exercisesAdded, Instant now) {
        Set<UUID> gyms = new LinkedHashSet<>();
        for (PropagatedEquipment item : store.propagate(before.id(), after.weightMin(), after.weightMax(), after.weightStep(), now)) {
            changes.recordScoped(GymService.scope(item.gymId()), GymEquipmentService.ENTITY, item.id(), SyncChangeKind.UPDATED, item.version());
            gyms.add(item.gymId());
            Map<String, Object> oldValue = new LinkedHashMap<>();
            Map<String, Object> newValue = new LinkedHashMap<>();
            diff("name", before.name(), after.name(), oldValue, newValue);
            diff("weightKind", before.weightKind(), after.weightKind(), oldValue, newValue);
            diff("weightMin", plain(item.oldMin()), plain(item.newMin()), oldValue, newValue);
            diff("weightMax", plain(item.oldMax()), plain(item.newMax()), oldValue, newValue);
            diff("weightStep", plain(item.oldStep()), plain(item.newStep()), oldValue, newValue);
            if (exercisesAdded) {
                newValue.put("exercisesAdded", true);
            }
            if (!newValue.isEmpty()) {
                history.record(null, new GymChangeService.Change(item.gymId(), before.id(), item.id(), GymChangeService.MANUFACTURER_DATA, oldValue, newValue));
            }
        }
        return gyms;
    }

    private static void diff(String field, Object before, Object after, Map<String, Object> oldValue, Map<String, Object> newValue) {
        if (!Objects.equals(before, after)) {
            oldValue.put(field, before);
            newValue.put(field, after);
        }
    }

    private static boolean differs(ModelRow found, ModelValues values, ManufacturerRecord record) {
        return (
            !Objects.equals(found.name(), values.name()) ||
            !Objects.equals(found.weightKind(), values.weightKind()) ||
            !same(found.weightMin(), values.weightMin()) ||
            !same(found.weightMax(), values.weightMax()) ||
            !same(found.weightStep(), values.weightStep()) ||
            !Objects.equals(found.status(), values.status()) ||
            !Objects.equals(found.productLine(), values.productLine()) ||
            !Objects.equals(found.articleNumber(), values.articleNumber()) ||
            !Objects.equals(found.externalId(), values.externalId()) ||
            (found.deviceTypeId() == null && values.deviceTypeId() != null) ||
            !found.adjustments().equals(record.adjustments())
        );
    }

    private static boolean same(BigDecimal a, BigDecimal b) {
        return a == null ? b == null : b != null && a.compareTo(b) == 0;
    }

    private static String plain(BigDecimal value) {
        return value == null ? null : value.stripTrailingZeros().toPlainString();
    }

    private static ModelValues values(ManufacturerRecord record, String typeId, String deviceTypeId, String manufacturerName) {
        EquipmentModel.SearchColumns search = EquipmentModel.searchColumns(record.modelName(), manufacturerName, record.productLine());
        return new ModelValues(
            record.modelName(),
            typeId,
            deviceTypeId,
            manufacturerName,
            record.productLine(),
            record.weightKind(),
            record.weightMinKg(),
            record.weightMaxKg(),
            record.weightStepKg(),
            record.status(),
            record.productLine(),
            record.articleNumber(),
            record.externalId(),
            search.name(),
            search.manufacturer(),
            search.text()
        );
    }

    private static void sample(Map<String, List<String>> samples, String kind, String name) {
        List<String> list = samples.computeIfAbsent(kind, key -> new ArrayList<>());
        if (list.size() < SAMPLES) {
            list.add(name);
        }
    }

    /** Aktive Gerätetypen: genaue Zuordnung über Namen und Synonyme, Vorschläge über den {@link DeviceTypeMatcher}. */
    private Types types() {
        Map<String, EquipmentCatalogStore.TypeRow> exact = new HashMap<>();
        List<DeviceTypeMatcher.Candidate> candidates = new ArrayList<>();
        for (EquipmentCatalogStore.TypeRow type : catalog.types(true)) {
            List<String> names = new ArrayList<>(List.of(type.nameDe(), type.nameEn()));
            names.addAll(List.of(JSON.readValue(type.synonyms() == null ? "[]" : type.synonyms(), String[].class)));
            for (String name : names) {
                String key = GymSearchText.normalize(name);
                if (!key.isEmpty()) {
                    exact.putIfAbsent(key, type);
                }
            }
            candidates.add(new DeviceTypeMatcher.Candidate(type.id(), type.kindId(), names));
        }
        return new Types(exact, new DeviceTypeMatcher(candidates));
    }

    private record Types(Map<String, EquipmentCatalogStore.TypeRow> byName, DeviceTypeMatcher matcher) {
        EquipmentCatalogStore.TypeRow exact(String typeHint) {
            return typeHint == null ? null : byName.get(GymSearchText.normalize(typeHint));
        }

        String suggest(ManufacturerRecord record) {
            return matcher.suggest(EquipmentType.OTHER.id(), record.typeHint(), record.modelName()).orElse(null);
        }
    }
}

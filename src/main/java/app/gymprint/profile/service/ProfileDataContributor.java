package app.gymprint.profile.service;

import app.gymprint.account.data.ImportIds;
import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.profile.domain.BodyMeasurement;
import app.gymprint.profile.domain.ExercisePreference;
import app.gymprint.profile.domain.FitnessProfile;
import app.gymprint.profile.domain.HealthDataConsent;
import app.gymprint.profile.domain.Limitation;
import app.gymprint.profile.domain.NoteOrigin;
import app.gymprint.profile.domain.PreferenceKind;
import app.gymprint.profile.domain.SettingProvenance;
import app.gymprint.profile.domain.TrainingNote;
import app.gymprint.profile.repository.BodyMeasurementRepository;
import app.gymprint.profile.repository.ExercisePreferenceRepository;
import app.gymprint.profile.repository.FitnessProfileRepository;
import app.gymprint.profile.repository.HealthDataConsentRepository;
import app.gymprint.profile.repository.LimitationRepository;
import app.gymprint.profile.repository.SettingProvenanceRepository;
import app.gymprint.profile.repository.TrainingNoteRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.GymprintException;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Datenvertrag des Fitnessprofils (#105), Feldnamen wie im Sync-Protokoll. Der Export enthält alles, auch
 * Gesundheitsangaben, Herkunft und den Verlauf der Einwilligungen (Auskunft nach Art. 15 DSGVO). Der Import ergänzt nur:
 * das Profil, wenn es keines gibt, Vorlieben und Notizen mit unbekannter ID. Gesundheitsangaben übernimmt er nur bei
 * gültiger Einwilligung (sonst Konflikt); Einwilligungen und Herkunft nie, weil eine Einwilligung nur die Person selbst
 * erteilen kann.
 */
@Component
class ProfileDataContributor implements UserDataContributor {

    static final String SECTION = "fitnessProfile";

    private final FitnessProfileRepository profiles;
    private final BodyMeasurementRepository measurements;
    private final LimitationRepository limitations;
    private final ExercisePreferenceRepository preferences;
    private final TrainingNoteRepository notes;
    private final HealthDataConsentRepository consents;
    private final SettingProvenanceRepository provenances;
    private final HealthConsents consentState;
    private final FitnessProfileSyncHandler profileHandler;
    private final BodyMeasurementSyncHandler measurementHandler;
    private final LimitationSyncHandler limitationHandler;
    private final ExercisePreferenceSyncHandler preferenceHandler;
    private final TrainingNoteSyncHandler noteHandler;
    private final ExerciseService exercises;
    private final SyncChangeRecorder changes;

    ProfileDataContributor(
        FitnessProfileRepository profiles,
        BodyMeasurementRepository measurements,
        LimitationRepository limitations,
        ExercisePreferenceRepository preferences,
        TrainingNoteRepository notes,
        HealthDataConsentRepository consents,
        SettingProvenanceRepository provenances,
        HealthConsents consentState,
        FitnessProfileSyncHandler profileHandler,
        BodyMeasurementSyncHandler measurementHandler,
        LimitationSyncHandler limitationHandler,
        ExercisePreferenceSyncHandler preferenceHandler,
        TrainingNoteSyncHandler noteHandler,
        ExerciseService exercises,
        SyncChangeRecorder changes
    ) {
        this.profiles = profiles;
        this.measurements = measurements;
        this.limitations = limitations;
        this.preferences = preferences;
        this.notes = notes;
        this.consents = consents;
        this.provenances = provenances;
        this.consentState = consentState;
        this.profileHandler = profileHandler;
        this.measurementHandler = measurementHandler;
        this.limitationHandler = limitationHandler;
        this.preferenceHandler = preferenceHandler;
        this.noteHandler = noteHandler;
        this.exercises = exercises;
        this.changes = changes;
    }

    record MeasurementRecord(String date, Double weightKg, Double bodyFatPct) {}

    record LimitationRecord(List<String> bodyAreas, List<String> avoidedMovements, String note, String activeSince) {}

    record PreferenceRecord(UUID exerciseId, String kind) {}

    record NoteRecord(UUID id, String text, String origin, boolean active) {}

    record ConsentRecord(int consentVersion, String grantedAt, String revokedAt) {}

    record ProvenanceRecord(String section, String origin, String recordedAt, String quote) {}

    @Override
    public int getOrder() {
        return UserDataOrder.FITNESS_PROFILE;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(
            FitnessProfile.class,
            BodyMeasurement.class,
            Limitation.class,
            ExercisePreference.class,
            TrainingNote.class,
            HealthDataConsent.class,
            SettingProvenance.class
        );
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        profiles.findByIdAndOwnerId(ownerId, ownerId).ifPresent(profile -> writer.write("profile", FitnessProfileSyncHandler.fieldsOfProfile(profile)));
        measurements
            .findAllByOwnerIdOrderByMeasuredOnAsc(ownerId)
            .forEach(m -> writer.write("bodyMeasurement", new MeasurementRecord(m.getMeasuredOn().toString(), ProfileValues.number(m.getWeightKg()), ProfileValues.number(m.getBodyFatPct()))));
        limitations.findByIdAndOwnerId(ownerId, ownerId).ifPresent(limitation -> writer.write("limitation", limitationRecord(limitation)));
        preferences.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).forEach(p -> writer.write("exercisePreference", new PreferenceRecord(p.getExerciseId(), p.getKind())));
        notes.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).forEach(n -> writer.write("trainingNote", new NoteRecord(n.getId(), n.getText(), n.getOrigin(), n.isActive())));
        consents
            .findAllByOwnerIdOrderByGrantedAtAscIdAsc(ownerId)
            .forEach(c -> writer.write("healthConsent", new ConsentRecord(c.getConsentVersion(), c.getGrantedAt().toString(), c.getRevokedAt() == null ? null : c.getRevokedAt().toString())));
        provenances
            .findAllByOwnerIdOrderBySectionAsc(ownerId)
            .forEach(p -> writer.write("provenance", new ProvenanceRecord(p.getSection(), p.getOrigin(), p.getRecordedAt().toString(), p.getQuote())));
    }

    private static LimitationRecord limitationRecord(Limitation limitation) {
        return new LimitationRecord(
            ProfileValues.split(limitation.getBodyAreas()),
            ProfileValues.split(limitation.getAvoidedMovements()),
            limitation.getNote(),
            limitation.getActiveSince() == null ? null : limitation.getActiveSince().toString()
        );
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        Counter profile = new Counter();
        for (Map<String, Object> file : readMaps(reader, "profile")) {
            Map<String, Object> record = new LinkedHashMap<>(file);
            record.keySet().retainAll(FitnessProfileSyncHandler.FIELDS);
            Optional<FitnessProfile> current = profiles.findByIdAndOwnerId(ownerId, ownerId);
            if (current.isPresent()) {
                profile.compare(FitnessProfileSyncHandler.fieldsOfProfile(current.get()).equals(withAllFields(record)));
                continue;
            }
            boolean health = record.get("birthYear") != null || record.get("heightCm") != null;
            if (health && !consentState.active(ownerId)) {
                // Ohne Einwilligung keine Körperdaten: Rest übernehmen, die Angabe zählt als Konflikt
                record.remove("birthYear");
                record.remove("heightCm");
                profile.conflicts++;
            }
            try {
                FitnessProfile created = new FitnessProfile(ownerId);
                record.forEach((field, value) -> profileHandler.set(created, field, value));
                FitnessProfile saved = profiles.saveAndFlush(created);
                changes.record(ownerId, FitnessProfileSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
                profile.created++;
            } catch (GymprintException e) {
                profile.conflicts++;
            }
        }
        boolean consent = consentState.active(ownerId);
        Counter body = new Counter();
        for (MeasurementRecord record : reader.read("bodyMeasurement", MeasurementRecord.class)) {
            LocalDate date;
            BigDecimal weight;
            BigDecimal fat;
            try {
                date = ProfileValues.date(record.date());
                weight = ProfileValues.optionalDecimal(record.weightKg(), ProfileValues.MIN_WEIGHT, ProfileValues.MAX_WEIGHT);
                fat = ProfileValues.optionalDecimal(record.bodyFatPct(), new BigDecimal("2"), ProfileValues.MAX_BODY_FAT);
            } catch (GymprintException e) {
                body.conflicts++;
                continue;
            }
            Optional<BodyMeasurement> current = measurements.findByOwnerIdAndMeasuredOn(ownerId, date);
            if (current.isPresent()) {
                body.compare(Objects.equals(current.get().getWeightKg(), weight) && Objects.equals(current.get().getBodyFatPct(), fat));
            } else if (!consent || (weight == null && fat == null)) {
                body.conflicts++;
            } else {
                measurementHandler.createImported(ownerId, date, weight, fat);
                body.created++;
            }
        }
        for (LimitationRecord record : reader.read("limitation", LimitationRecord.class)) {
            Optional<Limitation> current = limitations.findByIdAndOwnerId(ownerId, ownerId);
            if (current.isPresent()) {
                LimitationRecord stored = limitationRecord(current.get());
                body.compare(stored.bodyAreas().equals(nullToEmpty(record.bodyAreas())) && stored.avoidedMovements().equals(nullToEmpty(record.avoidedMovements())) && Objects.equals(stored.note(), record.note()));
                continue;
            }
            if (!consent) {
                body.conflicts++;
                continue;
            }
            Map<String, Object> fields = new LinkedHashMap<>();
            fields.put("bodyAreas", nullToEmpty(record.bodyAreas()));
            fields.put("avoidedMovements", nullToEmpty(record.avoidedMovements()));
            fields.put("note", record.note());
            try {
                limitationHandler.createImported(ownerId, fields);
                body.created++;
            } catch (GymprintException e) {
                body.conflicts++;
            }
        }
        Counter preference = new Counter();
        ImportIds ids = reader.ids();
        for (PreferenceRecord file : reader.read("exercisePreference", PreferenceRecord.class)) {
            UUID exerciseId = file.exerciseId() == null ? null : ids.resolve(file.exerciseId());
            String kind;
            try {
                kind = ProfileValues.wire(PreferenceKind.class, file.kind());
            } catch (GymprintException e) {
                preference.conflicts++;
                continue;
            }
            if (exerciseId == null || !exercises.referenceable(ownerId, exerciseId).map(exerciseId::equals).orElse(false)) {
                preference.conflicts++;
                continue;
            }
            Optional<ExercisePreference> current = preferences.findAllByOwnerIdAndExerciseId(ownerId, exerciseId).stream().findFirst();
            if (current.isPresent()) {
                preference.compare(current.get().getKind().equals(kind));
                continue;
            }
            preferenceHandler.create(ownerId, exerciseId, kind);
            preference.created++;
        }
        Counter note = new Counter();
        for (NoteRecord record : reader.read("trainingNote", NoteRecord.class)) {
            UUID id = record.id() == null ? UUID.randomUUID() : record.id();
            Optional<TrainingNote> current = notes.findByIdAndOwnerId(id, ownerId);
            if (current.isEmpty() && record.id() != null) {
                current = notes.findByIdAndOwnerId(ImportIds.replacement(ownerId, id), ownerId);
            }
            if (current.isPresent()) {
                note.compare(current.get().getText().equals(record.text()) && current.get().isActive() == record.active());
                continue;
            }
            if (notes.existsById(id)) {
                id = ImportIds.replacement(ownerId, id);
                if (notes.existsById(id)) {
                    note.conflicts++;
                    continue;
                }
            }
            try {
                String text = ProfileValues.requiredText(record.text(), ProfileValues.MAX_NOTE);
                String origin = record.origin() == null ? NoteOrigin.MANUAL.wire() : ProfileValues.wire(NoteOrigin.class, record.origin());
                noteHandler.create(ownerId, id, text, origin, record.active());
                note.created++;
            } catch (GymprintException e) {
                note.conflicts++;
            }
        }
        long created = profile.created + body.created + preference.created + note.created;
        long existing = profile.existing + body.existing + preference.existing + note.existing;
        long conflicts = profile.conflicts + body.conflicts + preference.conflicts + note.conflicts;
        return new ImportResult(
            SECTION,
            created,
            existing,
            conflicts,
            Map.of("profile", profile.result("profile"), "health", body.result("health"), "exercisePreference", preference.result("exercisePreference"), "trainingNote", note.result("trainingNote"))
        );
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> readMaps(UserDataReader reader, String type) {
        return (List<Map<String, Object>>) (List<?>) reader.read(type, Map.class);
    }

    private static Map<String, Object> withAllFields(Map<String, Object> record) {
        Map<String, Object> all = new LinkedHashMap<>();
        for (String field : List.of("mainGoal", "secondaryGoal", "experience", "trainingYears", "daysPerWeek", "preferredWeekdays", "sessionMinutes", "birthYear", "heightCm", "sex", "knownMaxes")) {
            all.put(field, record.get(field));
        }
        return all;
    }

    private static List<String> nullToEmpty(List<String> list) {
        return list == null ? List.of() : list;
    }

    private static final class Counter {

        long created;
        long existing;
        long conflicts;

        void compare(boolean same) {
            if (same) {
                existing++;
            } else {
                conflicts++;
            }
        }

        ImportResult result(String type) {
            return new ImportResult(type, created, existing, conflicts);
        }
    }

    @Override
    public void deleteAll(UUID ownerId) {
        provenances.deleteAllByOwnerId(ownerId);
        notes.deleteAllByOwnerId(ownerId);
        preferences.deleteAllByOwnerId(ownerId);
        limitations.deleteAllByOwnerId(ownerId);
        measurements.deleteAllByOwnerId(ownerId);
        profiles.deleteAllByOwnerId(ownerId);
        consents.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return (
            profiles.countByOwnerId(ownerId) +
            measurements.countByOwnerId(ownerId) +
            limitations.countByOwnerId(ownerId) +
            preferences.countByOwnerId(ownerId) +
            notes.countByOwnerId(ownerId) +
            consents.countByOwnerId(ownerId) +
            provenances.countByOwnerId(ownerId)
        );
    }
}

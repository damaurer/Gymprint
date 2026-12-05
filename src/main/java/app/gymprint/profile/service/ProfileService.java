package app.gymprint.profile.service;

import app.gymprint.profile.domain.BodyMeasurement;
import app.gymprint.profile.domain.ExercisePreference;
import app.gymprint.profile.domain.FitnessProfile;
import app.gymprint.profile.domain.Limitation;
import app.gymprint.profile.domain.PreferenceKind;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.domain.ProvenanceOrigin;
import app.gymprint.profile.domain.Sex;
import app.gymprint.profile.domain.TextVariant;
import app.gymprint.profile.domain.TrainingNote;
import app.gymprint.profile.repository.BodyMeasurementRepository;
import app.gymprint.profile.repository.ExercisePreferenceRepository;
import app.gymprint.profile.repository.FitnessProfileRepository;
import app.gymprint.profile.repository.LimitationRepository;
import app.gymprint.profile.repository.TrainingNoteRepository;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Einziger Zugang anderer Module zum Fitnessprofil (#105, docs/02 §3.2). Gesundheitsangaben (Körperdaten,
 * Einschränkungen) gibt er nur bei gültiger Einwilligung heraus, und dann nur als normierte Werte ohne Freitext; das
 * Geschlecht verlässt das Modul nie als Wert, nur als {@link TextVariant}. Keine Admin-API liest über ihn
 * Gesundheitsangaben.
 */
@Service
public class ProfileService {

    private final FitnessProfileRepository profiles;
    private final BodyMeasurementRepository measurements;
    private final LimitationRepository limitations;
    private final ExercisePreferenceRepository preferences;
    private final TrainingNoteRepository notes;
    private final HealthConsents consents;
    private final ProvenanceService provenance;
    private final FitnessProfileSyncHandler profileHandler;
    private final LimitationSyncHandler limitationHandler;
    private final ExercisePreferenceSyncHandler preferenceHandler;
    private final TrainingNoteSyncHandler noteHandler;
    private final Clock clock;

    ProfileService(
        FitnessProfileRepository profiles,
        BodyMeasurementRepository measurements,
        LimitationRepository limitations,
        ExercisePreferenceRepository preferences,
        TrainingNoteRepository notes,
        HealthConsents consents,
        ProvenanceService provenance,
        FitnessProfileSyncHandler profileHandler,
        LimitationSyncHandler limitationHandler,
        ExercisePreferenceSyncHandler preferenceHandler,
        TrainingNoteSyncHandler noteHandler,
        Clock clock
    ) {
        this.profiles = profiles;
        this.measurements = measurements;
        this.limitations = limitations;
        this.preferences = preferences;
        this.notes = notes;
        this.consents = consents;
        this.provenance = provenance;
        this.profileHandler = profileHandler;
        this.limitationHandler = limitationHandler;
        this.preferenceHandler = preferenceHandler;
        this.noteHandler = noteHandler;
        this.clock = clock;
    }

    /** Gesundheitsangaben (normiert, nur mit Einwilligung): Altersgruppe und Rundung macht der Aufrufer (AiRun). */
    public record HealthData(
        Integer birthYear,
        Integer heightCm,
        BigDecimal weightKg,
        LocalDate weighedOn,
        BigDecimal bodyFatPct,
        List<String> bodyAreas,
        List<String> avoidedMovements
    ) {
        public HealthData {
            bodyAreas = List.copyOf(bodyAreas);
            avoidedMovements = List.copyOf(avoidedMovements);
        }
    }

    /**
     * Was der Trainer über die Person wissen darf (FA-FIT-09): Ziel, Erfahrung, Verfügbarkeit, bekannte Bestwerte,
     * Vorlieben und aktive Notizen immer, Gesundheitsangaben nur mit Einwilligung ({@code health} sonst leer).
     */
    public record CoachProfile(
        String mainGoal,
        String secondaryGoal,
        String experience,
        Integer trainingYears,
        Integer daysPerWeek,
        List<DayOfWeek> preferredWeekdays,
        Integer sessionMinutes,
        Map<String, Double> knownMaxes,
        List<UUID> favoriteExercises,
        List<UUID> dislikedExercises,
        List<UUID> excludedExercises,
        List<String> notes,
        Optional<HealthData> health
    ) {}

    @Transactional(readOnly = true)
    public boolean healthConsent(UUID ownerId) {
        return consents.active(ownerId);
    }

    @Transactional(readOnly = true)
    public CoachProfile coachProfile(UUID ownerId) {
        FitnessProfile profile = profiles.findByIdAndOwnerId(ownerId, ownerId).orElse(null);
        List<UUID> favorites = new ArrayList<>();
        List<UUID> disliked = new ArrayList<>();
        List<UUID> excluded = new ArrayList<>();
        for (ExercisePreference preference : preferences.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)) {
            switch (PreferenceKind.valueOf(preference.getKind().toUpperCase(java.util.Locale.ROOT))) {
                case FAVORITE -> favorites.add(preference.getExerciseId());
                case DISLIKED -> disliked.add(preference.getExerciseId());
                case EXCLUDED -> excluded.add(preference.getExerciseId());
            }
        }
        List<String> activeNotes = notes.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).stream().filter(TrainingNote::isActive).map(TrainingNote::getText).toList();
        Optional<HealthData> health = consents.active(ownerId) ? Optional.of(health(ownerId, profile)) : Optional.empty();
        return new CoachProfile(
            profile == null ? null : profile.getMainGoal(),
            profile == null ? null : profile.getSecondaryGoal(),
            profile == null ? null : profile.getExperience(),
            profile == null ? null : profile.getTrainingYears(),
            profile == null ? null : profile.getDaysPerWeek(),
            profile == null ? List.of() : weekdays(profile.getPreferredWeekdays()),
            profile == null ? null : profile.getSessionMinutes(),
            profile == null ? Map.of() : ProfileValues.knownMaxes(profile.getKnownMaxes()),
            List.copyOf(favorites),
            List.copyOf(disliked),
            List.copyOf(excluded),
            activeNotes,
            health
        );
    }

    private HealthData health(UUID ownerId, FitnessProfile profile) {
        List<BodyMeasurement> all = measurements.findAllByOwnerIdOrderByMeasuredOnAsc(ownerId);
        BodyMeasurement weight = all.stream().filter(m -> m.getWeightKg() != null).max(Comparator.comparing(BodyMeasurement::getMeasuredOn)).orElse(null);
        BodyMeasurement fat = all.stream().filter(m -> m.getBodyFatPct() != null).max(Comparator.comparing(BodyMeasurement::getMeasuredOn)).orElse(null);
        Limitation limitation = limitations.findByIdAndOwnerId(ownerId, ownerId).orElse(null);
        return new HealthData(
            profile == null ? null : profile.getBirthYear(),
            profile == null ? null : profile.getHeightCm(),
            weight == null ? null : weight.getWeightKg(),
            weight == null ? null : weight.getMeasuredOn(),
            fat == null ? null : fat.getBodyFatPct(),
            limitation == null ? List.of() : ProfileValues.split(limitation.getBodyAreas()),
            limitation == null ? List.of() : ProfileValues.split(limitation.getAvoidedMovements())
        );
    }

    private static List<DayOfWeek> weekdays(Integer mask) {
        if (mask == null) {
            return List.of();
        }
        List<DayOfWeek> days = new ArrayList<>();
        for (DayOfWeek day : DayOfWeek.values()) {
            if ((mask & (1 << (day.getValue() - 1))) != 0) {
                days.add(day);
            }
        }
        return days;
    }

    /** Ausgeschlossene Übungen (FA-FIT-08): Der Trainer verwendet sie nie. */
    @Transactional(readOnly = true)
    public Set<UUID> excludedExercises(UUID ownerId) {
        Set<UUID> excluded = new LinkedHashSet<>();
        preferences.findAllByOwnerIdAndKind(ownerId, PreferenceKind.EXCLUDED.wire()).forEach(p -> excluded.add(p.getExerciseId()));
        return excluded;
    }

    /**
     * Textfassung für Reaktionen im Kontrahenten-Modus (docs/02 §3.2): nur {@code NEUTRAL}, {@code FEMALE} oder
     * {@code MALE}; ohne Angabe oder bei „divers“ neutral. Das Geschlecht selbst verlässt das Modul nie.
     */
    @Transactional(readOnly = true)
    public TextVariant textVariant(UUID ownerId) {
        String sex = profiles.findByIdAndOwnerId(ownerId, ownerId).map(FitnessProfile::getSex).orElse(null);
        if (Sex.FEMALE.wire().equals(sex)) {
            return TextVariant.FEMALE;
        }
        if (Sex.MALE.wire().equals(sex)) {
            return TextVariant.MALE;
        }
        return TextVariant.NEUTRAL;
    }

    /**
     * Hält fest, woher die Angaben eines Abschnitts stammen (E-28), z. B. aus dem Erstgespräch (#112). Zitate zu
     * Gesundheitsangaben werden ohne Einwilligung nicht gespeichert.
     */
    @Transactional
    public void recordProvenance(UUID ownerId, ProfileSection section, ProvenanceOrigin origin, Instant at, String quote, UUID conversationId) {
        String kept = quote == null || (section.health() && !consents.active(ownerId)) ? null : ProfileValues.optionalText(quote, ProfileValues.MAX_NOTE);
        provenance.record(ownerId, section, origin.wire(), at, kept, conversationId);
    }

    /**
     * Bestätigte Angaben aus dem Erstgespräch (#111, FA-ONB-09, FR-24). {@code null} bzw. leere Listen = nicht aus dem
     * Gespräch, bleibt, wie es ist. Einschränkungen nur mit Einwilligung; {@code quotes} je Abschnitt für die Herkunft.
     */
    public record ConversationAnswers(
        String mainGoal,
        String secondaryGoal,
        String experience,
        Integer trainingYears,
        Integer daysPerWeek,
        List<DayOfWeek> preferredWeekdays,
        Integer sessionMinutes,
        Limitations limitations,
        List<UUID> favorites,
        List<UUID> disliked,
        List<UUID> excluded,
        List<String> notes,
        Map<ProfileSection, String> quotes
    ) {
        public ConversationAnswers {
            preferredWeekdays = preferredWeekdays == null ? null : List.copyOf(preferredWeekdays);
            favorites = favorites == null ? List.of() : List.copyOf(favorites);
            disliked = disliked == null ? List.of() : List.copyOf(disliked);
            excluded = excluded == null ? List.of() : List.copyOf(excluded);
            notes = notes == null ? List.of() : List.copyOf(notes);
            quotes = quotes == null ? Map.of() : Map.copyOf(quotes);
        }
    }

    /** Einschränkungen aus dem Gespräch: normierte Bereiche und Bewegungen, Freitext nur im Profil. */
    public record Limitations(List<String> bodyAreas, List<String> avoidedMovements, String note) {
        public Limitations {
            bodyAreas = bodyAreas == null ? List.of() : List.copyOf(bodyAreas);
            avoidedMovements = avoidedMovements == null ? List.of() : List.copyOf(avoidedMovements);
        }
    }

    /**
     * Schreibt die bestätigten Angaben eines Erstgesprächs in einem Schritt (läuft in der Transaktion des Aufrufers):
     * über dieselben Handler wie die Warteschlange (Prüfung, Änderungsfolge, {@link ProfileChanged}), mit dem
     * Zeitpunkt der Bestätigung als Feldzeit, sodass spätere Änderungen in den Einstellungen gewinnen. Danach je
     * Abschnitt die Herkunft „aus dem Gespräch“ mit Datum und Zitat (Zitate zu Gesundheitsangaben nur mit
     * Einwilligung). Ohne Einwilligung bleiben Einschränkungen unberührt.
     *
     * @return die Abschnitte, die das Gespräch geschrieben hat
     */
    @Transactional
    public Set<ProfileSection> applyConversation(UUID ownerId, ConversationAnswers answers, UUID conversationId) {
        Instant now = clock.instant();
        Set<ProfileSection> written = new LinkedHashSet<>();
        Map<String, Object> profile = new java.util.LinkedHashMap<>();
        putIfPresent(profile, "mainGoal", answers.mainGoal(), written, ProfileSection.GOAL);
        putIfPresent(profile, "secondaryGoal", answers.secondaryGoal(), written, ProfileSection.GOAL);
        putIfPresent(profile, "experience", answers.experience(), written, ProfileSection.EXPERIENCE);
        putIfPresent(profile, "trainingYears", answers.trainingYears(), written, ProfileSection.EXPERIENCE);
        putIfPresent(profile, "daysPerWeek", answers.daysPerWeek(), written, ProfileSection.AVAILABILITY);
        if (answers.preferredWeekdays() != null) {
            int mask = 0;
            for (DayOfWeek day : answers.preferredWeekdays()) {
                mask |= 1 << (day.getValue() - 1);
            }
            profile.put("preferredWeekdays", mask == 0 ? null : mask);
            written.add(ProfileSection.AVAILABILITY);
        }
        putIfPresent(profile, "sessionMinutes", answers.sessionMinutes(), written, ProfileSection.AVAILABILITY);
        if (!profile.isEmpty()) {
            profileHandler.apply(ownerId, operation(FitnessProfileSyncHandler.ENTITY, ownerId, profile, now));
        }
        Limitations limitation = answers.limitations();
        if (limitation != null && consents.active(ownerId)) {
            Map<String, Object> patch = new java.util.LinkedHashMap<>();
            patch.put("bodyAreas", limitation.bodyAreas());
            patch.put("avoidedMovements", limitation.avoidedMovements());
            if (limitation.note() != null && !limitation.note().isBlank()) {
                patch.put("note", fit(limitation.note(), ProfileValues.MAX_LIMITATION_NOTE));
            }
            limitationHandler.apply(ownerId, operation(LimitationSyncHandler.ENTITY, ownerId, patch, now));
            written.add(ProfileSection.LIMITATIONS);
        }
        preference(ownerId, answers.favorites(), PreferenceKind.FAVORITE, now, written);
        preference(ownerId, answers.disliked(), PreferenceKind.DISLIKED, now, written);
        preference(ownerId, answers.excluded(), PreferenceKind.EXCLUDED, now, written);
        for (String note : answers.notes()) {
            String text = fit(note, ProfileValues.MAX_NOTE);
            if (text != null) {
                noteHandler.create(ownerId, UUID.randomUUID(), text, app.gymprint.profile.domain.NoteOrigin.CONVERSATION.wire(), true);
                written.add(ProfileSection.NOTES);
            }
        }
        for (ProfileSection section : written) {
            recordProvenance(ownerId, section, ProvenanceOrigin.CONVERSATION, now, answers.quotes().get(section), conversationId);
        }
        return written;
    }

    /** Freitext ohne Steuerzeichen, gekürzt; leer = {@code null}. */
    private static String fit(String text, int max) {
        if (text == null) {
            return null;
        }
        String clean = text.replaceAll("[\\p{Cntrl}&&[^\\n]]", " ").strip();
        if (clean.isEmpty()) {
            return null;
        }
        return clean.length() <= max ? clean : clean.substring(0, max - 1) + "…";
    }

    private static void putIfPresent(Map<String, Object> patch, String field, Object value, Set<ProfileSection> written, ProfileSection section) {
        if (value != null) {
            patch.put(field, value);
            written.add(section);
        }
    }

    private void preference(UUID ownerId, List<UUID> exercises, PreferenceKind kind, Instant now, Set<ProfileSection> written) {
        for (UUID exercise : exercises) {
            Map<String, Object> patch = new java.util.LinkedHashMap<>();
            patch.put("exerciseId", exercise.toString());
            patch.put("kind", kind.wire());
            preferenceHandler.apply(ownerId, operation(ExercisePreferenceSyncHandler.ENTITY, ProfileIds.exercisePreference(ownerId, exercise), patch, now));
            written.add(ProfileSection.PREFERENCES);
        }
    }

    private static SyncOperation operation(String entity, UUID id, Map<String, Object> patch, Instant at) {
        return new SyncOperation(UUID.randomUUID(), entity, id, null, SyncOperationType.CREATE, patch, null, at);
    }
}

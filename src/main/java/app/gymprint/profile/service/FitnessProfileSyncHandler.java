package app.gymprint.profile.service;

import app.gymprint.profile.domain.ExperienceLevel;
import app.gymprint.profile.domain.FitnessGoal;
import app.gymprint.profile.domain.FitnessProfile;
import app.gymprint.profile.domain.ProfileSection;
import app.gymprint.profile.domain.Sex;
import app.gymprint.profile.repository.FitnessProfileRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.sync.service.SyncProperties;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Year;
import java.util.Collection;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

/**
 * Fitnessprofil in der Synchronisation (#105): „neuester gewinnt“ je Feld, die ID ist die Profil-ID (sonst 404). Jedes
 * Feld lässt sich leeren ({@code null}). Geburtsjahr und Größe sind Gesundheitsangaben: Setzen nur mit Einwilligung
 * (403 {@code health-consent-required}), Leeren immer. Löschen ist nicht vorgesehen.
 */
@Component
public class FitnessProfileSyncHandler extends ProfileEntitySyncHandler<FitnessProfile> {

    public static final String ENTITY = "fitness-profile";

    static final Set<String> FIELDS = Set.of(
        "mainGoal",
        "secondaryGoal",
        "experience",
        "trainingYears",
        "daysPerWeek",
        "preferredWeekdays",
        "sessionMinutes",
        "birthYear",
        "heightCm",
        "sex",
        "knownMaxes"
    );

    private final FitnessProfileRepository profiles;
    private final HealthConsents consents;
    private final Clock clock;

    FitnessProfileSyncHandler(
        FitnessProfileRepository profiles,
        HealthConsents consents,
        ProvenanceService provenance,
        SyncChangeRecorder changes,
        Clock clock,
        SyncProperties properties,
        ApplicationEventPublisher events
    ) {
        super(changes, clock, properties, provenance, events);
        this.profiles = profiles;
        this.consents = consents;
        this.clock = clock;
    }

    @Override
    public String entity() {
        return ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.FIELD_LATEST_WINS;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() == SyncOperationType.DELETE || operation.op() == SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        if (!ownerId.equals(operation.id())) {
            throw new NotFoundException();
        }
        return super.apply(ownerId, operation);
    }

    @Override
    protected Set<ProfileSection> sections(Collection<String> fields) {
        Set<ProfileSection> sections = EnumSet.noneOf(ProfileSection.class);
        for (String field : fields) {
            sections.add(
                switch (field) {
                    case "mainGoal", "secondaryGoal" -> ProfileSection.GOAL;
                    case "experience", "trainingYears" -> ProfileSection.EXPERIENCE;
                    case "daysPerWeek", "preferredWeekdays", "sessionMinutes" -> ProfileSection.AVAILABILITY;
                    case "knownMaxes" -> ProfileSection.PERFORMANCE;
                    default -> ProfileSection.BODY;
                }
            );
        }
        return sections;
    }

    /** Ziel, Erfahrung, Tage pro Woche und Dauer (#109). */
    @Override
    protected boolean essential(SyncOperation operation, Set<String> applied) {
        return applied.stream().anyMatch(ESSENTIAL::contains);
    }

    static final Set<String> ESSENTIAL = Set.of("mainGoal", "experience", "daysPerWeek", "sessionMinutes");

    @Override
    protected Set<String> fields() {
        return FIELDS;
    }

    @Override
    protected Optional<FitnessProfile> find(UUID ownerId, UUID id) {
        return profiles.findByIdAndOwnerId(id, ownerId);
    }

    @Override
    protected boolean idTaken(UUID id) {
        return profiles.existsById(id);
    }

    @Override
    protected FitnessProfile newEntity(UUID ownerId, UUID id) {
        return new FitnessProfile(ownerId);
    }

    @Override
    protected void set(FitnessProfile entity, String field, Object value) {
        switch (field) {
            case "mainGoal" -> entity.changeMainGoal(ProfileValues.optionalWire(FitnessGoal.class, value));
            case "secondaryGoal" -> entity.changeSecondaryGoal(ProfileValues.optionalWire(FitnessGoal.class, value));
            case "experience" -> entity.changeExperience(ProfileValues.optionalWire(ExperienceLevel.class, value));
            case "trainingYears" -> entity.changeTrainingYears(ProfileValues.optionalInteger(value, 0, 80));
            case "daysPerWeek" -> entity.changeDaysPerWeek(ProfileValues.optionalInteger(value, 1, 7));
            case "preferredWeekdays" -> entity.changePreferredWeekdays(ProfileValues.optionalInteger(value, 0, 127));
            case "sessionMinutes" -> entity.changeSessionMinutes(ProfileValues.optionalInteger(value, 10, 300));
            case "birthYear" -> entity.changeBirthYear(health(entity, ProfileValues.optionalInteger(value, 1900, Year.now(clock).getValue())));
            case "heightCm" -> entity.changeHeightCm(health(entity, ProfileValues.optionalInteger(value, 80, 250)));
            case "sex" -> entity.changeSex(ProfileValues.optionalWire(Sex.class, value));
            case "knownMaxes" -> entity.changeKnownMaxes(ProfileValues.knownMaxes(value));
            default -> throw new IllegalArgumentException(field);
        }
    }

    private Integer health(FitnessProfile entity, Integer value) {
        if (value != null) {
            consents.require(entity.getOwnerId());
        }
        return value;
    }

    @Override
    protected Map<String, Object> fieldsOf(FitnessProfile entity) {
        return fieldsOfProfile(entity);
    }

    static Map<String, Object> fieldsOfProfile(FitnessProfile entity) {
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("mainGoal", entity.getMainGoal());
        fields.put("secondaryGoal", entity.getSecondaryGoal());
        fields.put("experience", entity.getExperience());
        fields.put("trainingYears", entity.getTrainingYears());
        fields.put("daysPerWeek", entity.getDaysPerWeek());
        fields.put("preferredWeekdays", entity.getPreferredWeekdays());
        fields.put("sessionMinutes", entity.getSessionMinutes());
        fields.put("birthYear", entity.getBirthYear());
        fields.put("heightCm", entity.getHeightCm());
        fields.put("sex", entity.getSex());
        Map<String, Double> maxes = ProfileValues.knownMaxes(entity.getKnownMaxes());
        fields.put("knownMaxes", maxes.isEmpty() ? null : maxes);
        return fields;
    }

    @Override
    protected FieldClocks clocks(FitnessProfile entity) {
        return FieldClocks.parse(entity.getFieldClock());
    }

    @Override
    protected void setClocks(FitnessProfile entity, FieldClocks clocks) {
        entity.changeFieldClock(clocks.format());
    }

    @Override
    protected FitnessProfile save(FitnessProfile entity) {
        return profiles.saveAndFlush(entity);
    }

    @Override
    protected void delete(FitnessProfile entity) {
        throw SyncErrors.operationNotAllowed();
    }

    @Override
    protected void forEach(UUID ownerId, Consumer<FitnessProfile> action) {
        profiles.findByIdAndOwnerId(ownerId, ownerId).ifPresent(action);
    }

    /** Leert Geburtsjahr und Größe außerhalb der Warteschlange (Widerruf mit Löschen). */
    void clearHealth(FitnessProfile entity, SyncChangeRecorder changes) {
        if (entity.getBirthYear() == null && entity.getHeightCm() == null) {
            return;
        }
        FieldClocks clocks = clocks(entity).with("birthYear", clock.instant()).with("heightCm", clock.instant());
        entity.changeBirthYear(null);
        entity.changeHeightCm(null);
        setClocks(entity, clocks);
        FitnessProfile saved = profiles.saveAndFlush(entity);
        changes.record(saved.getOwnerId(), ENTITY, saved.getId(), app.gymprint.sync.service.SyncChangeKind.UPDATED, saved.getVersion());
    }
}

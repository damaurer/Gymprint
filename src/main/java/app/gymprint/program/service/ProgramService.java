package app.gymprint.program.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.plan.service.PlanReferences.PlanContent;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.program.domain.ProgramDay;
import app.gymprint.program.domain.ProgramSettings;
import app.gymprint.program.domain.ProgramVersion;
import app.gymprint.program.domain.ScheduleOverride;
import app.gymprint.program.domain.TrainingProgram;
import app.gymprint.program.repository.ProgramDayRepository;
import app.gymprint.program.repository.ProgramSettingsRepository;
import app.gymprint.program.repository.ProgramVersionRepository;
import app.gymprint.program.repository.ScheduleOverrideRepository;
import app.gymprint.program.repository.TrainingProgramRepository;
import app.gymprint.settings.service.UserSettingsService;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.workout.service.ProgramSessions;
import app.gymprint.workout.service.WeeklyPlanSource;
import app.gymprint.workout.service.WeeklyStatsService;
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeSet;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Lazy;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Trainingsprogramm und Wochenplan (#106, docs/02 §3.3, §3.7.15, ADR 0079). Andere Module lesen das Programm nur hier:
 * aktives Programm mit Tagen ({@link #active}), Woche mit Zuständen und fälligem Tag nach {@link ScheduleRules}
 * ({@link #week}), und über {@link WeeklyPlanSource} geplante Einheiten, fälligen Tag und Programmtage für das Training.
 *
 * <p>Programme entstehen nur über {@link #activate}: höchstens ein aktives je Person (FR-12), eine neue Version beendet
 * die vorige. Die Wochentage kommen aus der Vorlage oder aus den bevorzugten Tagen im Fitnessprofil (FA-DAY-01).
 */
@Service
public class ProgramService implements WeeklyPlanSource {

    public static final String PROGRAM_ENTITY = "training-program";
    public static final String VERSION_ENTITY = "program-version";
    public static final int MAX_DAYS = 7;

    private final TrainingProgramRepository programs;
    private final ProgramVersionRepository versions;
    private final ProgramDayRepository days;
    private final ScheduleOverrideRepository overrides;
    private final ProgramSettingsRepository settings;
    private final PlanReferences plans;
    private final ProgramSessions sessions;
    private final UserSettingsService userSettings;
    private final UserProfileService profiles;
    private final ProfileService profile;
    private final WeeklyStatsService weeklyStats;
    private final SyncChangeRecorder changes;
    private final ApplicationEventPublisher publisher;
    private final CoachPlanService coachPlans;
    private final JsonMapper json;
    private final Clock clock;

    ProgramService(
        TrainingProgramRepository programs,
        ProgramVersionRepository versions,
        ProgramDayRepository days,
        ScheduleOverrideRepository overrides,
        ProgramSettingsRepository settings,
        PlanReferences plans,
        ProgramSessions sessions,
        // Einstellungen und Wochenwerte hängen über die UserDataRegistry bzw. WeeklyPlanSource am Training; ohne @Lazy Kreis
        @Lazy UserSettingsService userSettings,
        UserProfileService profiles,
        @Lazy ProfileService profile,
        @Lazy WeeklyStatsService weeklyStats,
        SyncChangeRecorder changes,
        ApplicationEventPublisher publisher,
        @Lazy CoachPlanService coachPlans,
        JsonMapper json,
        Clock clock
    ) {
        this.coachPlans = coachPlans;
        this.json = json;
        this.programs = programs;
        this.versions = versions;
        this.days = days;
        this.overrides = overrides;
        this.settings = settings;
        this.plans = plans;
        this.sessions = sessions;
        this.userSettings = userSettings;
        this.profiles = profiles;
        this.profile = profile;
        this.weeklyStats = weeklyStats;
        this.changes = changes;
        this.publisher = publisher;
        this.clock = clock;
    }

    /** Ein Trainingstag mit Kennzahlen seines Plans (Übungsanzahl, geschätzte Dauer). */
    public record DayView(UUID id, String label, Integer weekday, int position, UUID planId, String planName, int exerciseCount, int estimatedDurationSeconds) {}

    public record ActiveProgram(
        UUID programId,
        String name,
        UUID versionId,
        int versionNumber,
        LocalDate validFrom,
        String explanation,
        String split,
        Integer durationWeeks,
        String origin,
        List<DayView> days,
        Integer revertedToNumber
    ) {}

    /** Vorlage eines Trainingstags; {@code weekday} leer = aus dem Fitnessprofil. */
    public record DayDraft(String label, Integer weekday, UUID planId) {}

    /**
     * Vorlage einer Programmversion (#107/#108 aus einem Vorschlag, #110 Rückkehr, sonst Testdaten).
     *
     * @param origin {@code agent}, {@code manual} oder {@code reverted}
     * @param basis Momentaufnahme der verwendeten Daten als JSON (ab #107), sonst leer
     */
    public record ProgramDraft(
        String name,
        String explanation,
        String split,
        Integer durationWeeks,
        String origin,
        String basis,
        List<DayDraft> days,
        UUID proposalId,
        UUID revertedFromId,
        String revertReport
    ) {
        public ProgramDraft(String name, String explanation, String split, Integer durationWeeks, String origin, String basis, List<DayDraft> days) {
            this(name, explanation, split, durationWeeks, origin, basis, days, null, null, null);
        }

        /** Dieselbe Vorlage, entstanden aus dem Vorschlag {@code proposalId} (Änderungskarten im Verlauf, #110). */
        public ProgramDraft fromProposal(UUID proposalId) {
            return new ProgramDraft(name, explanation, split, durationWeeks, origin, basis, days, proposalId, revertedFromId, revertReport);
        }
    }

    @Transactional(readOnly = true)
    public Optional<ActiveProgram> active(UUID ownerId) {
        return programs.findFirstByOwnerIdAndStatus(ownerId, TrainingProgram.ACTIVE).flatMap(program -> activeOf(ownerId, program));
    }

    private Optional<ActiveProgram> activeOf(UUID ownerId, TrainingProgram program) {
        if (program.getActiveVersionId() == null) {
            return Optional.empty();
        }
        return versions
            .findByIdAndOwnerId(program.getActiveVersionId(), ownerId)
            .map(version -> {
                List<DayView> list = new ArrayList<>();
                for (ProgramDay day : days.findAllByOwnerIdAndVersionIdOrderByPositionAsc(ownerId, version.getId())) {
                    Optional<PlanContent> plan = plans.content(ownerId, day.getPlanId());
                    list.add(
                        new DayView(
                            day.getId(),
                            day.getLabel(),
                            day.getWeekday(),
                            day.getPosition(),
                            day.getPlanId(),
                            plan.map(PlanContent::name).orElse(null),
                            plan.map(content -> content.exercises().size()).orElse(0),
                            plan.map(PlanContent::estimatedDurationSeconds).orElse(0)
                        )
                    );
                }
                return new ActiveProgram(
                    program.getId(),
                    program.getName(),
                    version.getId(),
                    version.getNumber(),
                    version.getValidFrom(),
                    version.getExplanation(),
                    version.getSplit(),
                    version.getDurationWeeks(),
                    version.getOrigin(),
                    List.copyOf(list),
                    version.getRevertedFromId() == null ? null : versions.findByIdAndOwnerId(version.getRevertedFromId(), ownerId).map(ProgramVersion::getNumber).orElse(null)
                );
            });
    }

    /** Woche mit Zuständen und fälligem Tag; leer ohne Programm. {@code zone} leer = Zeitzone aus dem Profil. */
    @Transactional(readOnly = true)
    public Optional<ScheduleRules.Week> week(UUID ownerId, ZoneId zone) {
        return active(ownerId).map(program -> week(ownerId, program, zoneOf(ownerId, zone), null));
    }

    /** Woche ab {@code weekStart} (oder die laufende) des aktiven Programms. */
    ScheduleRules.Week week(UUID ownerId, ActiveProgram program, ZoneId zone, LocalDate weekStart) {
        int start = userSettings.weekStart(ownerId);
        LocalDate today = clock.instant().atZone(zone).toLocalDate();
        LocalDate from = weekStart != null ? weekStart : ScheduleRules.weekStart(today, start);
        List<ScheduleRules.Day> ruleDays = program.days().stream().map(day -> new ScheduleRules.Day(day.id().toString(), day.weekday())).toList();
        List<ScheduleRules.Override> ruleOverrides = new ArrayList<>();
        for (ScheduleOverride override : overrides.findAllByOwnerIdAndWeekStartGreaterThanEqual(ownerId, from)) {
            if (override.getWeekStart().equals(from)) {
                ruleOverrides.add(
                    new ScheduleRules.Override(
                        override.getProgramDayId().toString(),
                        override.getWeekStart(),
                        ScheduleRules.OverrideKind.parse(override.getKind()),
                        override.getNewDate()
                    )
                );
            }
        }
        Instant begin = from.atStartOfDay(zone).toInstant();
        Instant end = from.plusWeeks(1).atStartOfDay(zone).toInstant();
        List<ScheduleRules.Session> ruleSessions = sessions
            .endedBetween(ownerId, begin, end)
            .stream()
            .map(session -> new ScheduleRules.Session(session.endedAt(), session.programDayId() == null ? null : session.programDayId().toString()))
            .toList();
        return ScheduleRules.week(ruleDays, ruleOverrides, ruleSessions, today, from, zone, start);
    }

    /**
     * Tage mit geplantem Training ab {@code from} für {@code count} Tage (FA-DAY-05), mit Verschiebungen und schon
     * erledigten Tagen der laufenden Woche; leer ohne Programm. Für die Erinnerungen (#92).
     */
    @Transactional(readOnly = true)
    public Optional<java.util.Set<LocalDate>> plannedDates(UUID ownerId, ZoneId zone, LocalDate from, int count) {
        Optional<ActiveProgram> program = active(ownerId);
        if (program.isEmpty()) {
            return Optional.empty();
        }
        ZoneId effective = zoneOf(ownerId, zone);
        int start = userSettings.weekStart(ownerId);
        java.util.Set<LocalDate> result = new TreeSet<>();
        LocalDate last = from.plusDays(count - 1L);
        for (LocalDate week = ScheduleRules.weekStart(from, start); !week.isAfter(last); week = week.plusWeeks(1)) {
            for (ScheduleRules.Cell cell : week(ownerId, program.get(), effective, week).days()) {
                boolean planned = cell.entries().stream().anyMatch(entry -> entry.state() == ScheduleRules.State.PLANNED);
                if (planned && !cell.date().isBefore(from) && !cell.date().isAfter(last)) {
                    result.add(cell.date());
                }
            }
        }
        return Optional.of(result);
    }

    /** Zeitzone der Person (Profil), sonst UTC. */
    public ZoneId zoneOf(UUID ownerId, ZoneId requested) {
        if (requested != null) {
            return requested;
        }
        ZoneId zone = profiles.timeZone(ownerId);
        return zone != null ? zone : ZoneOffset.UTC;
    }

    // --- Programm aktivieren ---

    /**
     * Legt eine neue Programmversion an und macht sie aktiv (#106; genutzt von #108 Annahme und #110 Rückkehr). Gibt es
     * schon ein aktives Programm, wird es fortgeschrieben (neue Version, die vorige endet); sonst entsteht ein neues.
     * Pläne der Tage müssen der Person gehören. Danach stimmen Trainingstreue (Wochenwerte neu) und Erinnerungen.
     */
    @Transactional
    public ActiveProgram activate(UUID ownerId, ProgramDraft draft) {
        if (draft.name() == null || draft.name().isBlank() || draft.name().length() > TrainingProgram.MAX_NAME) {
            throw ProgramErrors.invalid();
        }
        if (draft.days() == null || draft.days().isEmpty() || draft.days().size() > MAX_DAYS) {
            throw ProgramErrors.invalid();
        }
        for (DayDraft day : draft.days()) {
            if (day.label() == null || day.label().isBlank() || day.label().length() > ProgramDay.MAX_LABEL) {
                throw ProgramErrors.invalid();
            }
            if (day.weekday() != null && (day.weekday() < 1 || day.weekday() > 7)) {
                throw ProgramErrors.invalid();
            }
            if (!plans.exists(ownerId, day.planId())) {
                throw ProgramErrors.invalid();
            }
        }
        Instant now = clock.instant();
        LocalDate today = now.atZone(zoneOf(ownerId, null)).toLocalDate();
        Optional<TrainingProgram> current = programs.findFirstByOwnerIdAndStatus(ownerId, TrainingProgram.ACTIVE);
        TrainingProgram program;
        int number;
        if (current.isPresent()) {
            program = current.get();
            if (program.getActiveVersionId() != null) {
                versions.findByIdAndOwnerId(program.getActiveVersionId(), ownerId).ifPresent(previous -> {
                    previous.end(now);
                    ProgramVersion saved = versions.saveAndFlush(previous);
                    changes.record(ownerId, VERSION_ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
                });
            }
            number = versions.findAllByOwnerIdAndProgramIdOrderByNumberAsc(ownerId, program.getId()).stream().mapToInt(ProgramVersion::getNumber).max().orElse(0) + 1;
        } else {
            program = new TrainingProgram(UUID.randomUUID(), ownerId);
            number = 1;
        }
        program.changeName(draft.name().strip());
        boolean created = program.isNew();
        // Erst ohne Version speichern: Die Version verweist auf das Programm
        program = programs.saveAndFlush(program);
        ProgramVersion version = new ProgramVersion(UUID.randomUUID(), ownerId, program.getId(), number);
        version.changeValidFrom(today);
        version.changeExplanation(clip(draft.explanation(), ProgramVersion.MAX_EXPLANATION));
        version.changeSplit(clip(draft.split(), 60));
        version.changeDurationWeeks(draft.durationWeeks());
        version.changeOrigin(draft.origin() == null ? "agent" : draft.origin());
        version.changeBasis(draft.basis() == null || draft.basis().isBlank() ? "{}" : draft.basis());
        version.changeProposalId(draft.proposalId());
        version.changeRevertedFromId(draft.revertedFromId());
        version.changeRevertReport(draft.revertReport());
        version = versions.saveAndFlush(version);

        List<Integer> weekdays = weekdays(ownerId, draft.days());
        List<Map<String, Object>> content = new ArrayList<>();
        for (int i = 0; i < draft.days().size(); i++) {
            DayDraft input = draft.days().get(i);
            ProgramDay day = new ProgramDay(UUID.randomUUID(), ownerId, version.getId());
            day.changeLabel(input.label().strip());
            day.changeWeekday(weekdays.get(i));
            day.changePosition(i);
            day.changePlanId(input.planId());
            ProgramDay saved = days.saveAndFlush(day);
            changes.record(ownerId, ProgramDaySyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
            content.add(snapshotDay(ownerId, saved));
        }
        // Inhalt zum Beginn der Version: Grundlage einer späteren Rückkehr (#110, FA-PROG-18)
        version.changeContent(json.writeValueAsString(content));
        version = versions.saveAndFlush(version);
        // erst jetzt melden: der Spiegel bekommt Inhalt und Stand der Version in einem
        changes.record(ownerId, VERSION_ENTITY, version.getId(), SyncChangeKind.CREATED, version.getVersion());
        program.changeActiveVersionId(version.getId());
        program = programs.saveAndFlush(program);
        changes.record(ownerId, PROGRAM_ENTITY, program.getId(), created ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, program.getVersion());
        if (settings.findByIdAndOwnerId(ownerId, ownerId).isEmpty()) {
            ProgramSettings fresh = settings.saveAndFlush(new ProgramSettings(ownerId));
            changes.record(ownerId, ProgramSettingsSyncHandler.ENTITY, fresh.getId(), SyncChangeKind.CREATED, fresh.getVersion());
        }
        weeklyStats.rebuild(ownerId);
        publisher.publishEvent(new ProgramScheduleChanged(ownerId));
        return activeOf(ownerId, program).orElseThrow();
    }

    /** Tag einer Version für die Momentaufnahme: Bezeichnung, Wochentag, Reihenfolge, Plan und seine Übungen. */
    private Map<String, Object> snapshotDay(UUID ownerId, ProgramDay day) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("label", day.getLabel());
        item.put("weekday", day.getWeekday());
        item.put("position", day.getPosition());
        item.put("planId", day.getPlanId() == null ? null : day.getPlanId().toString());
        item.put("exercises", coachPlans.programPlanWire(ownerId, day.getPlanId()).orElse(List.of()));
        return item;
    }

    /**
     * Wochentage der Tage (FA-DAY-01): aus der Vorlage; fehlen sie, aus den bevorzugten Tagen im Fitnessprofil, aufgefüllt
     * mit gleichmäßig verteilten Tagen (Mo/Mi/Fr bei drei).
     */
    List<Integer> weekdays(UUID ownerId, List<DayDraft> drafts) {
        if (drafts.stream().allMatch(day -> day.weekday() != null)) {
            return drafts.stream().map(DayDraft::weekday).toList();
        }
        List<Integer> preferred = profile.coachProfile(ownerId).preferredWeekdays().stream().map(DayOfWeek::getValue).toList();
        List<Integer> assigned = assignWeekdays(drafts.size(), preferred);
        List<Integer> result = new ArrayList<>();
        for (int i = 0; i < drafts.size(); i++) {
            result.add(drafts.get(i).weekday() != null ? drafts.get(i).weekday() : assigned.get(i));
        }
        return result;
    }

    /** {@code count} Wochentage, bevorzugte zuerst, dann gleichmäßig verteilt; aufsteigend. */
    static List<Integer> assignWeekdays(int count, List<Integer> preferred) {
        int[][] spread = { {}, { 1 }, { 1, 4 }, { 1, 3, 5 }, { 1, 2, 4, 5 }, { 1, 2, 3, 4, 5 }, { 1, 2, 3, 4, 5, 6 }, { 1, 2, 3, 4, 5, 6, 7 } };
        TreeSet<Integer> chosen = new TreeSet<>();
        for (Integer day : preferred) {
            if (chosen.size() < count && day != null && day >= 1 && day <= 7) {
                chosen.add(day);
            }
        }
        for (int day : spread[Math.min(count, 7)]) {
            if (chosen.size() < count) {
                chosen.add(day);
            }
        }
        for (int day = 1; day <= 7 && chosen.size() < count; day++) {
            chosen.add(day);
        }
        return List.copyOf(chosen);
    }

    private static String clip(String value, int max) {
        if (value == null || value.isBlank()) {
            return null;
        }
        String stripped = value.strip();
        return stripped.length() > max ? stripped.substring(0, max) : stripped;
    }

    // --- WeeklyPlanSource ---

    @Override
    @Transactional(readOnly = true)
    public Optional<Integer> plannedCount(UUID ownerId, LocalDate weekStart) {
        LocalDate weekEnd = weekStart.plusDays(6);
        // Version, die in der Woche galt: zuletzt begonnen bis Wochenende und nicht vor Wochenbeginn beendet
        return versions
            .findAllByOwnerIdOrderByValidFromAscNumberAsc(ownerId)
            .stream()
            .filter(version -> !version.getValidFrom().isAfter(weekEnd))
            .filter(version -> version.getEndedAt() == null || !version.getEndedAt().atZone(ZoneOffset.UTC).toLocalDate().isBefore(weekStart))
            .max(Comparator.comparing(ProgramVersion::getValidFrom).thenComparing(ProgramVersion::getNumber))
            .map(version -> days.findAllByOwnerIdAndVersionIdOrderByPositionAsc(ownerId, version.getId()).size())
            .filter(count -> count > 0);
    }

    @Override
    @Transactional(readOnly = true)
    public boolean ownsDay(UUID ownerId, UUID programDayId) {
        return programDayId != null && days.existsByIdAndOwnerId(programDayId, ownerId);
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<DueDay> dueDay(UUID ownerId, ZoneId zone) {
        Optional<ActiveProgram> program = active(ownerId);
        if (program.isEmpty()) {
            return Optional.empty();
        }
        ScheduleRules.Week week = week(ownerId, program.get(), zoneOf(ownerId, zone), null);
        DayView due = week.dueDayId() == null ? null : dayOf(program.get(), week.dueDayId());
        return Optional.of(
            new DueDay(
                due == null ? null : due.id(),
                due == null ? null : due.label(),
                due == null ? null : due.planId(),
                due == null ? null : due.planName(),
                week.today(),
                week.weekComplete(),
                week.plannedCount()
            )
        );
    }

    static DayView dayOf(ActiveProgram program, String id) {
        return program.days().stream().filter(day -> day.id().toString().equals(id)).findFirst().orElse(null);
    }
}

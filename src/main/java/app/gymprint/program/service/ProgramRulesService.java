package app.gymprint.program.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.program.domain.ProgramRulesSetting;
import app.gymprint.program.repository.ProgramRulesRepository;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.web.rest.errors.ProblemTypes;
import java.time.Duration;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ObjectNode;

/**
 * Regeln der Planaktualisierung (#110, FA-ADM-09): lesen ({@link #current}, bei jedem Nachtlauf und jeder Anforderung
 * neu, also wirksam ohne Neuauslieferung) und ändern aus der Administration ({@link #change}) mit Prüfung der Grenzen
 * und Eintrag im Änderungsprotokoll (nur die Namen der geänderten Werte, {@link AdminAuditService}).
 */
@Service
public class ProgramRulesService {

    private static final Logger LOG = LoggerFactory.getLogger(ProgramRulesService.class);

    public static final String TARGET = "program_rules";
    public static final String ACTION = "program.rules.change";

    /** Grenzen der Werte (docs/03 A13). */
    public static final LocalTime LATEST_END = LocalTime.of(7, 0);
    public static final Duration MIN_WINDOW = Duration.ofMinutes(30);

    private final ProgramRulesRepository repository;
    private final AdminAuditService audit;
    private final JsonMapper json;

    ProgramRulesService(ProgramRulesRepository repository, AdminAuditService audit, JsonMapper json) {
        this.repository = repository;
        this.audit = audit;
        this.json = json;
    }

    /** Regeln mit Stand für die Administration. */
    public record Current(long version, ProgramRules rules, ProgramRules defaults) {}

    /** Geltende Regeln; ohne gespeicherte Werte (oder bei unlesbarem Inhalt) der Standard. */
    @Transactional(readOnly = true)
    public ProgramRules current() {
        return repository.findById(ProgramRulesSetting.ID).map(this::parse).orElse(ProgramRules.DEFAULTS);
    }

    @Transactional(readOnly = true)
    public Current overview() {
        ProgramRulesSetting setting = setting();
        return new Current(setting.getVersion(), parse(setting), ProgramRules.DEFAULTS);
    }

    /**
     * Ändert die Regeln; {@code version} muss dem gelesenen Stand entsprechen (sonst 409). Werte außerhalb der Grenzen
     * ergeben 400 {@code error.program.rulesInvalid} mit {@code field}. Ohne Änderung kein Protokolleintrag.
     */
    @Transactional
    public Current change(UUID actorId, long version, ProgramRules rules) {
        ProgramRulesSetting setting = setting();
        if (setting.getVersion() != version) {
            throw new ObjectOptimisticLockingFailureException(ProgramRulesSetting.class, ProgramRulesSetting.ID);
        }
        validate(rules);
        ProgramRules before = parse(setting);
        List<String> changed = changedFields(before, rules);
        if (!changed.isEmpty()) {
            setting.changeRules(json.writeValueAsString(rules));
            setting = repository.saveAndFlush(setting);
            audit.record(actorId, ACTION, TARGET, ProgramRulesSetting.ID, String.join(",", changed));
        }
        return new Current(setting.getVersion(), parse(setting), ProgramRules.DEFAULTS);
    }

    /** Protokoll der Änderungen (neueste zuerst). */
    @Transactional(readOnly = true)
    public List<AdminAuditService.AuditEventDto> history(int limit) {
        return audit.listByTargetTypes(List.of(TARGET), limit);
    }

    /** Prüft die Grenzen; der erste Verstoß nennt sein Feld. */
    static void validate(ProgramRules rules) {
        if (rules.nightStart() == null || rules.nightEnd() == null) {
            throw invalid("nightStart");
        }
        if (rules.nightEnd().isAfter(LATEST_END)) {
            throw invalid("nightEnd");
        }
        if (!rules.nightEnd().isAfter(rules.nightStart()) || Duration.between(rules.nightStart(), rules.nightEnd()).compareTo(MIN_WINDOW) < 0) {
            throw invalid("nightStart");
        }
        range("manualLimit", rules.manualLimit(), 1, 50);
        range("validityDays", rules.validityDays(), 1, 60);
        range("maxExchangePercent", rules.maxExchangePercent(), 10, 100);
        range("acceptancePercent", rules.acceptancePercent(), 0, 100);
        ProgramRules.Thresholds t = rules.thresholds();
        range("thresholds.stagnatingExercises", t.stagnatingExercises(), 1, 10);
        range("thresholds.exceedingExercises", t.exceedingExercises(), 1, 10);
        range("thresholds.exceedSessions", t.exceedSessions(), 1, 10);
        range("thresholds.exceedReps", t.exceedReps(), 1, 20);
        range("thresholds.minAdherencePercent", t.minAdherencePercent(), 10, 100);
        range("thresholds.adherenceWeeks", t.adherenceWeeks(), 1, 12);
        range("thresholds.minFulfilmentPercent", t.minFulfilmentPercent(), 10, 100);
        range("thresholds.replacedTimes", t.replacedTimes(), 1, 20);
        range("thresholds.moves", t.moves(), 1, 20);
        range("thresholds.unchangedWeeks", t.unchangedWeeks(), 2, 52);
        if (!(t.maxRating() >= 1.0 && t.maxRating() <= 5.0) || Math.round(t.maxRating() * 2) != t.maxRating() * 2) {
            throw invalid("thresholds.maxRating");
        }
    }

    /** Namen der geänderten Werte für das Protokoll, z. B. {@code manualLimit} oder {@code signals.stagnation}. */
    static List<String> changedFields(ProgramRules before, ProgramRules after) {
        List<String> changed = new ArrayList<>();
        compare(changed, "nightStart", before.nightStart(), after.nightStart());
        compare(changed, "nightEnd", before.nightEnd(), after.nightEnd());
        compare(changed, "manualLimit", before.manualLimit(), after.manualLimit());
        compare(changed, "validityDays", before.validityDays(), after.validityDays());
        compare(changed, "maxExchangePercent", before.maxExchangePercent(), after.maxExchangePercent());
        compare(changed, "acceptancePercent", before.acceptancePercent(), after.acceptancePercent());
        for (Map.Entry<String, Boolean> signal : before.signals().entrySet()) {
            compare(changed, "signals." + signal.getKey(), signal.getValue(), after.signals().get(signal.getKey()));
        }
        ProgramRules.Thresholds a = before.thresholds();
        ProgramRules.Thresholds b = after.thresholds();
        compare(changed, "thresholds.stagnatingExercises", a.stagnatingExercises(), b.stagnatingExercises());
        compare(changed, "thresholds.exceedingExercises", a.exceedingExercises(), b.exceedingExercises());
        compare(changed, "thresholds.exceedSessions", a.exceedSessions(), b.exceedSessions());
        compare(changed, "thresholds.exceedReps", a.exceedReps(), b.exceedReps());
        compare(changed, "thresholds.minAdherencePercent", a.minAdherencePercent(), b.minAdherencePercent());
        compare(changed, "thresholds.adherenceWeeks", a.adherenceWeeks(), b.adherenceWeeks());
        compare(changed, "thresholds.minFulfilmentPercent", a.minFulfilmentPercent(), b.minFulfilmentPercent());
        compare(changed, "thresholds.replacedTimes", a.replacedTimes(), b.replacedTimes());
        compare(changed, "thresholds.moves", a.moves(), b.moves());
        compare(changed, "thresholds.unchangedWeeks", a.unchangedWeeks(), b.unchangedWeeks());
        compare(changed, "thresholds.maxRating", a.maxRating(), b.maxRating());
        return changed;
    }

    private static void compare(List<String> changed, String name, Object before, Object after) {
        if (!Objects.equals(before, after)) {
            changed.add(name);
        }
    }

    private static void range(String field, int value, int min, int max) {
        if (value < min || value > max) {
            throw invalid(field);
        }
    }

    private static GymprintException invalid(String field) {
        return new GymprintException(HttpStatus.BAD_REQUEST, ProblemTypes.VALIDATION, "error.program.rulesInvalid") {
            @Override
            public Map<String, Object> getProperties() {
                return Map.of("field", field);
            }
        };
    }

    /** Gespeicherte Werte über den Standard gelegt: fehlende Werte (auch künftige) bleiben beim Standard. */
    private ProgramRules parse(ProgramRulesSetting setting) {
        try {
            JsonNode stored = json.readTree(setting.getRules());
            if (!(stored instanceof ObjectNode overlay) || overlay.isEmpty()) {
                return ProgramRules.DEFAULTS;
            }
            ObjectNode merged = json.valueToTree(ProgramRules.DEFAULTS);
            overlay.properties().forEach(entry -> {
                if (entry.getValue() instanceof ObjectNode child && merged.get(entry.getKey()) instanceof ObjectNode base) {
                    base.setAll(child);
                } else if (!entry.getValue().isNull()) {
                    merged.set(entry.getKey(), entry.getValue());
                }
            });
            return json.treeToValue(merged, ProgramRules.class);
        } catch (JacksonException | IllegalArgumentException e) {
            LOG.warn("program_rules unreadable, using defaults ({})", e.getClass().getSimpleName());
            return ProgramRules.DEFAULTS;
        }
    }

    private ProgramRulesSetting setting() {
        return repository.findById(ProgramRulesSetting.ID).orElseThrow(() -> new IllegalStateException("program_rules missing"));
    }
}

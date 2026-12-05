package app.gymprint.plan.service;

import app.gymprint.exercise.domain.WireValue;
import app.gymprint.plan.domain.PlanGroupType;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import tools.jackson.core.JacksonException;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Gruppen von Planübungen (#61, FA-TYPE-10, FA-TYPE-11, ADR 0035): Supersatz und Zirkel über Runden, AMRAP über ein
 * Zeitfenster, EMOM über eine Minutenzahl. Jede Planübung der Gruppe trägt {@code groupId}, {@code groupType} und
 * dieselben {@code groupParams}; eine Gruppenänderung ändert also alle ihre Planübungen (Konflikt bei Überschneidung,
 * {@link PlanMerge}). Die Planübungen einer Gruppe stehen im Plan unmittelbar hintereinander.
 *
 * <p>Parameter je Art (ganze Zahlen):
 *
 * <ul>
 *   <li>{@code superset}, {@code circuit}: {@code rounds} 1 bis {@value #MAX_ROUNDS} (Pflicht)
 *   <li>{@code amrap}: {@code timeCapSeconds} 60 bis {@value #MAX_TIME_CAP_SECONDS} (Pflicht)
 *   <li>{@code emom}: {@code minutes} 1 bis {@value #MAX_MINUTES} (Pflicht)
 *   <li>alle: {@code restAfterSeconds} 0 bis 3600, Pause nach jeder Runde bzw. nach dem Zeitfenster
 * </ul>
 */
public final class PlanGroups {

    public static final int MAX_ROUNDS = 50;
    public static final int MAX_TIME_CAP_SECONDS = 7200;
    public static final int MAX_MINUTES = 120;
    public static final int MAX_REST_AFTER_SECONDS = 3600;

    static final String ROUNDS = "rounds";
    static final String TIME_CAP = "timeCapSeconds";
    static final String MINUTES = "minutes";
    static final String REST_AFTER = "restAfterSeconds";

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};

    private PlanGroups() {}

    /** Prüft die Parameter einer Gruppe roh aus dem Patch; ungültige Werte ergeben {@code error.validation}. */
    static void checkParams(PlanGroupType type, Object value) {
        if (!(value instanceof Map<?, ?> map)) {
            throw PlanErrors.invalid();
        }
        String main = mainKey(type);
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            if (entry.getValue() == null) {
                continue;
            }
            Object key = entry.getKey();
            if (main.equals(key)) {
                checkInteger(entry.getValue(), mainMin(type), mainMax(type));
            } else if (REST_AFTER.equals(key)) {
                checkInteger(entry.getValue(), 0, MAX_REST_AFTER_SECONDS);
            } else {
                throw PlanErrors.invalid();
            }
        }
        if (map.get(main) == null) {
            throw PlanErrors.invalid();
        }
    }

    /** Gleiche Gruppe heißt gleiche Art und Parameter, und ihre Planübungen stehen hintereinander. */
    static boolean consistent(List<PlanExerciseData> exercises) {
        Set<UUID> closed = new HashSet<>();
        PlanExerciseData previous = null;
        for (PlanExerciseData exercise : exercises) {
            UUID group = exercise.groupId();
            if (previous != null && previous.groupId() != null && !previous.groupId().equals(group)) {
                closed.add(previous.groupId());
            }
            if (group != null) {
                if (closed.contains(group)) {
                    return false;
                }
                if (
                    previous != null &&
                    group.equals(previous.groupId()) &&
                    (!Objects.equals(previous.groupType(), exercise.groupType()) || !Objects.equals(previous.groupParams(), exercise.groupParams()))
                ) {
                    return false;
                }
            }
            previous = exercise;
        }
        return true;
    }

    /** Ganzzahliger Parameter aus kanonischem JSON-Text; fehlt er, {@code 0}. */
    static int param(String groupParams, String key) {
        if (groupParams == null) {
            return 0;
        }
        try {
            Object value = JSON.readValue(groupParams, MAP).get(key);
            return value instanceof Number number ? number.intValue() : 0;
        } catch (JacksonException e) {
            throw new IllegalStateException("group params unreadable", e);
        }
    }

    static PlanGroupType type(String wire) {
        return WireValue.parse(PlanGroupType.class, wire);
    }

    private static String mainKey(PlanGroupType type) {
        return switch (type) {
            case SUPERSET, CIRCUIT -> ROUNDS;
            case AMRAP -> TIME_CAP;
            case EMOM -> MINUTES;
        };
    }

    private static int mainMin(PlanGroupType type) {
        return type == PlanGroupType.AMRAP ? 60 : 1;
    }

    private static int mainMax(PlanGroupType type) {
        return switch (type) {
            case SUPERSET, CIRCUIT -> MAX_ROUNDS;
            case AMRAP -> MAX_TIME_CAP_SECONDS;
            case EMOM -> MAX_MINUTES;
        };
    }

    private static void checkInteger(Object value, int min, int max) {
        if (value instanceof Number number) {
            double d = number.doubleValue();
            if (d == Math.rint(d) && d >= min && d <= max) {
                return;
            }
        }
        throw PlanErrors.invalid();
    }
}

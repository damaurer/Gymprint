package app.gymprint.ai.service;

import app.gymprint.ai.service.OnboardingExtraction.Extraction;
import app.gymprint.ai.service.OnboardingExtraction.Finding;
import app.gymprint.ai.service.OnboardingState.Contradiction;
import app.gymprint.ai.service.OnboardingState.Field;
import app.gymprint.profile.domain.ExperienceLevel;
import app.gymprint.profile.domain.FitnessGoal;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/**
 * Feste Regeln des Erstgesprächs (#111, docs/02 §3.7.14 Schritte 3 bis 5): Die Fachlogik entscheidet, was noch fehlt;
 * das Modell versteht nur und formuliert. {@link #apply} übernimmt eine Antwort in den Feldstand (Antwortvorschläge,
 * Ja/Nein auf die gestellte Frage, Werte mit Sicherheit, Widersprüche), {@link #next} wählt das wichtigste offene Feld:
 * Widersprüche und unsichere Pflichtfelder, fehlende Pflichtfelder, Einwilligung, optionale Felder, sonst die
 * Zusammenfassung. Bekannte Felder werden nie erneut gefragt (FA-ONB-03), fehlende Pflichtangaben nach der zweiten
 * Nachfrage mit genannter Annahme ergänzt (FA-ONB-04), nach etwa zehn Rückfragen ist Schluss (FA-ONB-07).
 */
final class OnboardingRules {

    /** Grenze der Rückfragen (FA-ONB-07). */
    static final int MAX_QUESTIONS = 10;

    /** So oft fragt der Agent höchstens nach demselben Pflichtfeld oder Widerspruch. */
    static final int MAX_ASKS = 2;

    /** Annahmen für fehlende Pflichtfelder (FA-ONB-04: „Ich gehe von Einsteiger aus“). */
    static final Map<OnboardingField, Object> ASSUMPTIONS;

    static {
        Map<OnboardingField, Object> assumptions = new EnumMap<>(OnboardingField.class);
        assumptions.put(OnboardingField.GOAL, FitnessGoal.GENERAL_FITNESS.wire());
        assumptions.put(OnboardingField.EXPERIENCE, ExperienceLevel.BEGINNER.wire());
        assumptions.put(OnboardingField.DAYS_PER_WEEK, 3);
        assumptions.put(OnboardingField.SESSION_MINUTES, 60);
        ASSUMPTIONS = java.util.Collections.unmodifiableMap(assumptions);
    }

    /** Ziele, die sich gleichzeitig ausschließen (FA-ONB-06: „Kraft und Abnehmen gleichzeitig“). */
    static final List<Set<String>> EXCLUSIVE_GOALS = List.of(
        Set.of(FitnessGoal.STRENGTH.wire(), FitnessGoal.FAT_LOSS.wire()),
        Set.of(FitnessGoal.HYPERTROPHY.wire(), FitnessGoal.ENDURANCE.wire()),
        Set.of(FitnessGoal.STRENGTH.wire(), FitnessGoal.ENDURANCE.wire())
    );

    /** Tage mal Dauer weicht um mehr als diesen Faktor von der genannten Wochenzeit ab: Widerspruch. */
    static final double AVAILABILITY_TOLERANCE = 1.5;

    /** Kürzeste sinnvolle Einheit, wenn die Dauer aus Wochenzeit und Tagen folgt. */
    static final int MIN_DERIVED_MINUTES = 20;

    static final String YES = "yes";
    static final String NO = "no";
    /** Antwortvorschlag „Reicht so, erstell den Plan“. */
    static final String ENOUGH = "enough";

    private OnboardingRules() {}

    /** Nächster Schritt: eine Frage ({@code kind} aus {@link OnboardingState}) oder die Zusammenfassung. */
    record Step(String kind, OnboardingField field, Contradiction contradiction, List<OnboardingField> assumed) {
        boolean summary() {
            return OnboardingState.ASK_SUMMARY.equals(kind);
        }
    }

    // --- Antwort übernehmen -----------------------------------------------------------------------------------------

    /**
     * Übernimmt eine Antwort. {@code chip}: gewählter Antwortvorschlag (Wert), sonst {@code null}. Gesundheitsangaben
     * kommen nur mit Einwilligung als Fund {@link OnboardingField#LIMITATIONS}; das stellt der Aufrufer sicher.
     *
     * @return die Person möchte keine weiteren Fragen („Reicht so“)
     */
    static boolean apply(OnboardingState state, Extraction extraction, String chip, boolean inSummary) {
        OnboardingState.Question pending = state.pending;
        Map<OnboardingField, Finding> findings = new EnumMap<>(OnboardingField.class);
        findings.putAll(extraction.findings());
        String answer = extraction.answer();
        boolean enough = extraction.enough() || ENOUGH.equals(chip);
        OnboardingField asked = pending == null || pending.field == null ? null : field(pending.field);

        if (chip != null && !ENOUGH.equals(chip) && pending != null) {
            if (YES.equals(chip) || NO.equals(chip)) {
                answer = chip;
            } else if (OnboardingState.ASK_FIELD.equals(pending.kind) && asked != null) {
                Object value = chipValue(asked, chip);
                if (value != null) {
                    findings.put(asked, new Finding(value, null, 1.0));
                }
            } else if (OnboardingState.ASK_CONTRADICTION.equals(pending.kind) && Contradiction.GOALS.equals(pending.field)) {
                findings.put(OnboardingField.GOAL, new Finding(chip, null, 1.0));
            } else if (OnboardingState.ASK_GYM_CHOICE.equals(pending.kind)) {
                chooseGym(state, chip);
            }
        }

        // Ja/Nein auf die gestellte Frage
        if (pending != null && answer != null) {
            switch (pending.kind) {
                case OnboardingState.ASK_CONFIRM -> {
                    if (asked != null && !findings.containsKey(asked)) {
                        Field field = state.field(asked);
                        if (YES.equals(answer) && field.value != null) {
                            field.status = OnboardingState.CONFIRMED;
                            field.confidence = 1.0;
                        } else if (NO.equals(answer)) {
                            field.clear();
                        }
                    }
                }
                case OnboardingState.ASK_FIELD -> {
                    if (asked != null && !findings.containsKey(asked)) {
                        Object value = yesNoValue(asked, answer);
                        if (value != null) {
                            state.field(asked).set(value, 1.0, null, OnboardingState.CONFIRMED);
                            if (asked == OnboardingField.PREFERENCES) {
                                state.field(OnboardingField.EXCLUSIONS).set(emptyExclusions(), 1.0, null, OnboardingState.CONFIRMED);
                            }
                        }
                    }
                }
                case OnboardingState.ASK_GYM_CHOICE -> {
                    if (NO.equals(answer)) {
                        chooseGym(state, NO);
                    }
                }
                default -> {}
            }
        }

        // Ziele: zwei, die sich ausschließen, sind ein Widerspruch (FA-ONB-06)
        Contradiction goalConflict = open(state, Contradiction.GOALS);
        if (goalConflict != null) {
            Finding chosen = findings.get(OnboardingField.GOAL);
            if (chosen != null && goalConflict.values.contains(String.valueOf(chosen.value()))) {
                String other = goalConflict.values.stream().filter(goal -> !goal.equals(chosen.value())).findFirst().orElse(null);
                state.field(OnboardingField.GOAL).set(chosen.value(), 1.0, chosen.quote(), OnboardingState.CONFIRMED);
                if (other != null) {
                    state.field(OnboardingField.SECONDARY_GOAL).set(other, 1.0, null, OnboardingState.RECOGNIZED);
                }
                state.contradictions.remove(goalConflict);
                findings.remove(OnboardingField.GOAL);
                findings.remove(OnboardingField.SECONDARY_GOAL);
            }
        } else if (extraction.goals().size() >= 2) {
            String first = extraction.goals().get(0);
            String second = extraction.goals().get(1);
            if (exclusive(first, second)) {
                state.contradictions.add(new Contradiction(Contradiction.GOALS, List.of(first, second)));
                findings.remove(OnboardingField.GOAL);
                findings.remove(OnboardingField.SECONDARY_GOAL);
            } else {
                findings.putIfAbsent(OnboardingField.GOAL, new Finding(first, null, OnboardingExtraction.FALLBACK_CONFIDENCE));
                findings.putIfAbsent(OnboardingField.SECONDARY_GOAL, new Finding(second, null, OnboardingExtraction.FALLBACK_CONFIDENCE));
            }
        }

        // Werte übernehmen
        for (Map.Entry<OnboardingField, Finding> entry : findings.entrySet()) {
            OnboardingField key = entry.getKey();
            Finding finding = entry.getValue();
            Field field = state.field(key);
            Object before = field.known() ? field.value : null;
            if (field.known() && Objects.equals(field.value, finding.value())) {
                if (finding.confidence() >= OnboardingExtraction.SURE && !OnboardingState.ASSUMED.equals(field.status)) {
                    field.status = OnboardingState.CONFIRMED;
                }
                continue;
            }
            String status = finding.confidence() >= OnboardingExtraction.SURE ? OnboardingState.RECOGNIZED : OnboardingState.UNCERTAIN;
            if (finding.confidence() >= 1.0) {
                status = OnboardingState.CONFIRMED;
            }
            if (key == OnboardingField.GYM && finding.value() instanceof Map<?, ?> gym) {
                String kind = String.valueOf(gym.get("kind"));
                if ("choice".equals(kind)) {
                    status = OnboardingState.UNCERTAIN;
                } else if ("unknown".equals(kind)) {
                    // nicht gefunden: nicht erneut fragen, nichts schreiben
                    field.asked = Math.max(1, field.asked);
                    continue;
                }
            }
            field.set(finding.value(), finding.confidence(), finding.quote(), status);
            if (OnboardingState.ASSUMED.equals(field.status) || state.assumptions.contains(key.wire())) {
                state.assumptions.remove(key.wire());
            }
            if (inSummary && before != null) {
                state.corrections++;
            }
        }
        if (!extraction.notes().isEmpty()) {
            Field notes = state.field(OnboardingField.NOTES);
            List<String> all = new ArrayList<>();
            if (notes.value instanceof List<?> list) {
                list.forEach(item -> all.add(String.valueOf(item)));
            }
            for (String note : extraction.notes()) {
                if (!all.contains(note) && all.size() < 5) {
                    all.add(note);
                }
            }
            notes.set(all, OnboardingExtraction.FALLBACK_CONFIDENCE, null, OnboardingState.RECOGNIZED);
        }

        availability(state, extraction, findings);
        return enough;
    }

    /** Wochenzeit gegen Tage mal Dauer (FA-ONB-06); fehlt die Dauer, folgt sie aus Wochenzeit und Tagen. */
    private static void availability(OnboardingState state, Extraction extraction, Map<OnboardingField, Finding> findings) {
        Contradiction open = open(state, Contradiction.AVAILABILITY);
        if (open != null && (findings.containsKey(OnboardingField.DAYS_PER_WEEK) || findings.containsKey(OnboardingField.SESSION_MINUTES) || extraction.weeklyMinutes() != null)) {
            // Rückfrage beantwortet: die neue Angabe gilt
            state.contradictions.remove(open);
            if (extraction.weeklyMinutes() == null) {
                return;
            }
            if (findings.containsKey(OnboardingField.DAYS_PER_WEEK) && findings.containsKey(OnboardingField.SESSION_MINUTES)) {
                return;
            }
            if (findings.containsKey(OnboardingField.DAYS_PER_WEEK)) {
                state.field(OnboardingField.SESSION_MINUTES).clear();
            } else if (findings.containsKey(OnboardingField.SESSION_MINUTES)) {
                state.field(OnboardingField.DAYS_PER_WEEK).clear();
            } else {
                state.field(OnboardingField.SESSION_MINUTES).clear();
            }
        }
        Integer weekly = extraction.weeklyMinutes();
        if (weekly == null) {
            return;
        }
        Integer days = integer(state, OnboardingField.DAYS_PER_WEEK);
        Integer minutes = integer(state, OnboardingField.SESSION_MINUTES);
        if (days != null && minutes != null) {
            int product = days * minutes;
            if (product > weekly * AVAILABILITY_TOLERANCE || product * AVAILABILITY_TOLERANCE < weekly) {
                state.contradictions.add(new Contradiction(Contradiction.AVAILABILITY, List.of(days.toString(), minutes.toString(), weekly.toString())));
            }
        } else if (days != null) {
            int per = weekly / days;
            if (per < MIN_DERIVED_MINUTES) {
                state.contradictions.add(new Contradiction(Contradiction.AVAILABILITY, List.of(days.toString(), "", weekly.toString())));
            } else {
                int rounded = Math.max(OnboardingExtraction.MIN_MINUTES, Math.min(OnboardingExtraction.MAX_MINUTES, Math.round(per / 5f) * 5));
                state.field(OnboardingField.SESSION_MINUTES).set(rounded, 0.7, null, OnboardingState.RECOGNIZED);
            }
        } else if (minutes != null) {
            int derived = Math.round((float) weekly / minutes);
            if (derived >= OnboardingExtraction.MIN_DAYS && derived <= OnboardingExtraction.MAX_DAYS) {
                // unsicher: die Person bestätigt die Zahl der Tage
                state.field(OnboardingField.DAYS_PER_WEEK).set(derived, 0.5, null, OnboardingState.UNCERTAIN);
            }
        }
    }

    // --- Nächster Schritt -------------------------------------------------------------------------------------------

    /**
     * Wählt den nächsten Schritt und merkt ihn als offene Frage vor (zählt Rückfragen und Nachfragen je Feld). Bei der
     * Zusammenfassung werden fehlende Pflichtfelder mit Annahmen ergänzt.
     *
     * @param enough die Person bittet um den Plan (FA-ONB-07)
     * @param inSummary die Zusammenfassung war schon offen: nur Widersprüche, unsichere Pflichtfelder und Einwilligung
     * @param repeated erneutes Gespräch (FA-ONB-14): keine optionalen Fragen
     */
    static Step next(OnboardingState state, boolean enough, boolean inSummary, boolean repeated) {
        if (enough || state.questions >= MAX_QUESTIONS) {
            return summary(state, List.of());
        }
        List<OnboardingField> assumed = new ArrayList<>();
        for (Iterator<Contradiction> it = state.contradictions.iterator(); it.hasNext(); ) {
            Contradiction contradiction = it.next();
            if (contradiction.asked >= MAX_ASKS) {
                // zweimal nachgefragt: die erste Angabe gilt
                if (Contradiction.GOALS.equals(contradiction.kind) && !state.known(OnboardingField.GOAL)) {
                    state.field(OnboardingField.GOAL).set(contradiction.values.get(0), 0.7, null, OnboardingState.RECOGNIZED);
                    state.field(OnboardingField.SECONDARY_GOAL).set(contradiction.values.get(1), 0.7, null, OnboardingState.RECOGNIZED);
                }
                it.remove();
                continue;
            }
            contradiction.asked++;
            return ask(state, OnboardingState.ASK_CONTRADICTION, null, contradiction, assumed);
        }
        for (OnboardingField field : OnboardingField.REQUIRED) {
            Field value = state.field(field);
            if (OnboardingState.UNCERTAIN.equals(value.status)) {
                if (value.asked >= MAX_ASKS) {
                    assume(state, field, value.value);
                    assumed.add(field);
                    continue;
                }
                return ask(state, OnboardingState.ASK_CONFIRM, field, null, assumed);
            }
        }
        for (OnboardingField field : OnboardingField.REQUIRED) {
            Field value = state.field(field);
            if (OnboardingState.MISSING.equals(value.status)) {
                if (value.asked >= MAX_ASKS) {
                    // nach der zweiten Nachfrage: genannte Annahme (FA-ONB-04)
                    assume(state, field, ASSUMPTIONS.get(field));
                    assumed.add(field);
                    continue;
                }
                return ask(state, OnboardingState.ASK_FIELD, field, null, assumed);
            }
        }
        Field limitations = state.field(OnboardingField.LIMITATIONS);
        if (OnboardingState.CONSENT_OPEN.equals(state.consent) && !state.passages.isEmpty() && limitations.asked < MAX_ASKS) {
            return ask(state, OnboardingState.ASK_CONSENT, OnboardingField.LIMITATIONS, null, assumed);
        }
        Field gym = state.field(OnboardingField.GYM);
        if (OnboardingState.UNCERTAIN.equals(gym.status) && gym.value instanceof Map<?, ?> choice && "choice".equals(choice.get("kind")) && gym.asked < MAX_ASKS) {
            return ask(state, OnboardingState.ASK_GYM_CHOICE, OnboardingField.GYM, null, assumed);
        }
        if (!inSummary && !repeated) {
            for (OnboardingField field : OnboardingField.ASKED) {
                Field value = state.field(field);
                if (value.asked > 0 || !OnboardingState.MISSING.equals(value.status)) {
                    continue;
                }
                if (field == OnboardingField.LOCATION_DETECTION && !gymChosen(state)) {
                    continue;
                }
                if (field == OnboardingField.LIMITATIONS && (state.consent != null || !state.passages.isEmpty())) {
                    continue;
                }
                if (field == OnboardingField.PREFERENCES) {
                    state.field(OnboardingField.EXCLUSIONS).asked++;
                }
                return ask(state, OnboardingState.ASK_FIELD, field, null, assumed);
            }
        }
        return summary(state, assumed);
    }

    private static Step ask(OnboardingState state, String kind, OnboardingField field, Contradiction contradiction, List<OnboardingField> assumed) {
        if (field != null) {
            state.field(field).asked++;
        }
        state.questions++;
        state.pending = new OnboardingState.Question(kind, field != null ? field.wire() : contradiction.kind, List.of());
        return new Step(kind, field, contradiction, List.copyOf(assumed));
    }

    private static Step summary(OnboardingState state, List<OnboardingField> before) {
        List<OnboardingField> assumed = new ArrayList<>(before);
        for (OnboardingField field : OnboardingField.REQUIRED) {
            Field value = state.field(field);
            if (OnboardingState.MISSING.equals(value.status)) {
                assume(state, field, ASSUMPTIONS.get(field));
                assumed.add(field);
            } else if (OnboardingState.UNCERTAIN.equals(value.status)) {
                assume(state, field, value.value);
                assumed.add(field);
            }
        }
        Field gym = state.field(OnboardingField.GYM);
        if (OnboardingState.UNCERTAIN.equals(gym.status)) {
            gym.clear();
        }
        state.contradictions.clear();
        state.pending = new OnboardingState.Question(OnboardingState.ASK_SUMMARY, null, List.of());
        return new Step(OnboardingState.ASK_SUMMARY, null, null, assumed);
    }

    private static void assume(OnboardingState state, OnboardingField field, Object value) {
        state.field(field).set(value, null, null, OnboardingState.ASSUMED);
        if (!state.assumptions.contains(field.wire())) {
            state.assumptions.add(field.wire());
        }
    }

    // --- Hilfen -----------------------------------------------------------------------------------------------------

    static boolean exclusive(String first, String second) {
        return EXCLUSIVE_GOALS.stream().anyMatch(pair -> pair.contains(first) && pair.contains(second) && !first.equals(second));
    }

    private static Contradiction open(OnboardingState state, String kind) {
        return state.contradictions.stream().filter(c -> kind.equals(c.kind)).findFirst().orElse(null);
    }

    static OnboardingField field(String wire) {
        for (OnboardingField field : OnboardingField.values()) {
            if (field.wire().equals(wire)) {
                return field;
            }
        }
        return null;
    }

    static Integer integer(OnboardingState state, OnboardingField field) {
        Field value = state.fields.get(field.wire());
        if (value == null || value.value == null || OnboardingState.MISSING.equals(value.status) || OnboardingState.CONSENT_NEEDED.equals(value.status)) {
            return null;
        }
        return value.value instanceof Number number ? number.intValue() : null;
    }

    /** Ist ein festes Gym oder ein Anbieter gewählt (dann fragt der Agent nach der Standorterkennung)? */
    static boolean gymChosen(OnboardingState state) {
        Field gym = state.fields.get(OnboardingField.GYM.wire());
        if (gym == null || !gym.known() || !(gym.value instanceof Map<?, ?> value)) {
            return false;
        }
        Object kind = value.get("kind");
        return "gym".equals(kind) || "provider".equals(kind);
    }

    /** Wert eines Antwortvorschlags für ein Feld; {@code null}, wenn er nicht passt. */
    static Object chipValue(OnboardingField field, String chip) {
        return switch (field) {
            case GOAL, SECONDARY_GOAL -> OnboardingExtraction.wires(FitnessGoal.class).contains(chip) ? chip : null;
            case EXPERIENCE -> OnboardingExtraction.wires(ExperienceLevel.class).contains(chip) ? chip : null;
            case DAYS_PER_WEEK -> bounded(chip, OnboardingExtraction.MIN_DAYS, OnboardingExtraction.MAX_DAYS);
            case SESSION_MINUTES -> bounded(chip, OnboardingExtraction.MIN_MINUTES, OnboardingExtraction.MAX_MINUTES);
            default -> null;
        };
    }

    private static Integer bounded(String chip, int min, int max) {
        try {
            int value = Integer.parseInt(chip);
            return value >= min && value <= max ? value : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }

    /** Ja/Nein als Wert eines optionalen Felds: Schalter direkt, „Nein“ heißt sonst „nichts davon“. */
    private static Object yesNoValue(OnboardingField field, String answer) {
        return switch (field) {
            case AUTO_UPDATE, LOCATION_DETECTION -> YES.equals(answer);
            case GYM -> NO.equals(answer) ? Map.of("kind", "none") : null;
            case LIMITATIONS -> NO.equals(answer) ? emptyLimitations() : null;
            case PREFERENCES -> NO.equals(answer) ? emptyPreferences() : null;
            default -> null;
        };
    }

    static Map<String, Object> emptyLimitations() {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("bodyAreas", List.of());
        value.put("avoidedMovements", List.of());
        return value;
    }

    static Map<String, Object> emptyPreferences() {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("favorites", List.of());
        value.put("disliked", List.of());
        return value;
    }

    static Map<String, Object> emptyExclusions() {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("exercises", List.of());
        value.put("unresolved", List.of());
        return value;
    }

    /** Auswahl unter mehreren Gym-Treffern ({@code gym:<id>}, {@code provider:<id>}) oder „keines davon“. */
    private static void chooseGym(OnboardingState state, String chip) {
        Field gym = state.field(OnboardingField.GYM);
        if (!(gym.value instanceof Map<?, ?> choice) || !"choice".equals(choice.get("kind"))) {
            return;
        }
        if (NO.equals(chip)) {
            gym.clear();
            return;
        }
        Object candidates = choice.get("candidates");
        if (!(candidates instanceof List<?> list)) {
            return;
        }
        for (Object candidate : list) {
            if (candidate instanceof Map<?, ?> option && chip.equals(option.get("kind") + ":" + option.get("id"))) {
                Map<String, Object> chosen = new LinkedHashMap<>();
                chosen.put("kind", option.get("kind"));
                chosen.put("id", option.get("id"));
                chosen.put("name", option.get("name"));
                gym.set(chosen, 1.0, gym.quote, OnboardingState.CONFIRMED);
                return;
            }
        }
    }
}

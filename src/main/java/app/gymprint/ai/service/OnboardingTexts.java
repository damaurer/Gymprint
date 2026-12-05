package app.gymprint.ai.service;

import app.gymprint.ai.service.OnboardingState.Chip;
import app.gymprint.ai.service.OnboardingState.Contradiction;
import app.gymprint.ai.service.OnboardingState.Field;
import app.gymprint.profile.domain.ExperienceLevel;
import app.gymprint.profile.domain.FitnessGoal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.springframework.context.MessageSource;
import org.springframework.stereotype.Component;

/**
 * Texte des Erstgesprächs, die der Server selbst schreibt (#111, {@code i18n/onboarding*.properties}): Begrüßung,
 * Rückfall-Fragen, Hinweise, Antwortvorschläge und die Zusammenfassung aus dem Feldstand (FA-ONB-08, nicht vom Modell).
 * Sprache nach App-Sprache ({@code de}, {@code en}).
 */
@Component
class OnboardingTexts {

    private final MessageSource texts;

    OnboardingTexts(MessageSource texts) {
        this.texts = texts;
    }

    String text(String language, String key, Object... args) {
        return texts.getMessage(key, args.length == 0 ? null : args, key, locale(language));
    }

    /** Sprache der Person als {@code de} oder {@code en}. */
    static String language(String language) {
        return language != null && language.toLowerCase(Locale.ROOT).startsWith("en") ? "en" : "de";
    }

    static Locale locale(String language) {
        return Locale.forLanguageTag("en".equals(language) ? "en" : "de");
    }

    String fieldLabel(String language, OnboardingField field) {
        return text(language, "onboarding.field." + field.wire());
    }

    /** Rückfall-Frage zum Schritt (genau eine Frage). */
    String question(String language, OnboardingRules.Step step, OnboardingState state) {
        return switch (step.kind()) {
            case OnboardingState.ASK_CONFIRM -> text(language, "onboarding.question.confirm", fieldLabel(language, step.field()), value(language, step.field(), state.field(step.field()).value));
            case OnboardingState.ASK_CONSENT -> text(language, "onboarding.question.consent");
            case OnboardingState.ASK_GYM_CHOICE -> text(language, "onboarding.question.gym_choice");
            case OnboardingState.ASK_CHANGES -> text(language, "onboarding.question.changes");
            case OnboardingState.ASK_CONTRADICTION -> contradiction(language, step.contradiction());
            default -> text(language, "onboarding.question." + step.field().wire());
        };
    }

    private String contradiction(String language, Contradiction contradiction) {
        if (Contradiction.GOALS.equals(contradiction.kind)) {
            return text(language, "onboarding.question.contradiction.goals", goal(language, contradiction.values.get(0)), goal(language, contradiction.values.get(1)));
        }
        List<String> values = contradiction.values;
        if (values.get(1).isEmpty()) {
            return text(language, "onboarding.question.contradiction.availabilityShort", values.get(0), "", values.get(2));
        }
        return text(language, "onboarding.question.contradiction.availability", values.get(0), values.get(1), values.get(2));
    }

    /** Thema der Frage für das Modell (ohne Gesundheitsangaben). */
    String topic(String language, OnboardingRules.Step step, OnboardingState state) {
        return switch (step.kind()) {
            case OnboardingState.ASK_CONSENT -> "consent";
            case OnboardingState.ASK_CONTRADICTION -> "contradiction " + step.contradiction().kind + ": " + contradiction(language, step.contradiction());
            case OnboardingState.ASK_CONFIRM -> "confirm " + step.field().wire() + ": " + value(language, step.field(), state.field(step.field()).value);
            case OnboardingState.ASK_GYM_CHOICE -> "gym_choice";
            case OnboardingState.ASK_CHANGES -> "changes";
            default -> step.field().wire();
        };
    }

    /** Antwortvorschläge zum Schritt; „Reicht so“ immer dabei, sobald die Pflichtfelder bekannt sind. */
    List<Chip> chips(String language, OnboardingRules.Step step, OnboardingState state) {
        List<Chip> chips = new ArrayList<>();
        switch (step.kind()) {
            case OnboardingState.ASK_FIELD -> {
                switch (step.field()) {
                    case GOAL -> {
                        for (String goal : OnboardingExtraction.wires(FitnessGoal.class)) {
                            chips.add(new Chip(goal(language, goal), goal));
                        }
                    }
                    case EXPERIENCE -> {
                        for (String level : List.of(ExperienceLevel.BEGINNER.wire(), ExperienceLevel.INTERMEDIATE.wire(), ExperienceLevel.ADVANCED.wire())) {
                            chips.add(new Chip(text(language, "onboarding.value.experience." + level), level));
                        }
                    }
                    case DAYS_PER_WEEK -> {
                        for (int days : new int[] { 2, 3, 4, 5 }) {
                            chips.add(new Chip(text(language, "onboarding.value.days", days), Integer.toString(days)));
                        }
                    }
                    case SESSION_MINUTES -> {
                        for (int minutes : new int[] { 30, 45, 60, 90 }) {
                            chips.add(new Chip(text(language, "onboarding.value.minutes", minutes), Integer.toString(minutes)));
                        }
                    }
                    case GYM -> chips.add(new Chip(text(language, "onboarding.chip.gymNone"), OnboardingRules.NO));
                    case LIMITATIONS -> chips.add(new Chip(text(language, "onboarding.chip.limitationsNone"), OnboardingRules.NO));
                    case PREFERENCES -> chips.add(new Chip(text(language, "onboarding.chip.preferencesNone"), OnboardingRules.NO));
                    case AUTO_UPDATE, LOCATION_DETECTION -> {
                        chips.add(new Chip(text(language, "onboarding.chip.yes"), OnboardingRules.YES));
                        chips.add(new Chip(text(language, "onboarding.chip.no"), OnboardingRules.NO));
                    }
                    default -> {}
                }
            }
            case OnboardingState.ASK_CONFIRM -> {
                chips.add(new Chip(text(language, "onboarding.chip.yes"), OnboardingRules.YES));
                chips.add(new Chip(text(language, "onboarding.chip.no"), OnboardingRules.NO));
            }
            case OnboardingState.ASK_CONSENT -> {
                chips.add(new Chip(text(language, "onboarding.chip.consentGrant"), OnboardingState.Turn.CONSENT_GRANTED));
                chips.add(new Chip(text(language, "onboarding.chip.consentDecline"), OnboardingState.Turn.CONSENT_DECLINED));
            }
            case OnboardingState.ASK_CONTRADICTION -> {
                if (Contradiction.GOALS.equals(step.contradiction().kind)) {
                    for (String goal : step.contradiction().values) {
                        chips.add(new Chip(goal(language, goal), goal));
                    }
                }
            }
            case OnboardingState.ASK_GYM_CHOICE -> {
                if (state.field(OnboardingField.GYM).value instanceof Map<?, ?> choice && choice.get("candidates") instanceof List<?> candidates) {
                    for (Object candidate : candidates) {
                        if (candidate instanceof Map<?, ?> option) {
                            chips.add(new Chip(String.valueOf(option.get("name")), option.get("kind") + ":" + option.get("id")));
                        }
                    }
                }
                chips.add(new Chip(text(language, "onboarding.chip.gymOther"), OnboardingRules.NO));
            }
            case OnboardingState.ASK_CHANGES -> chips.add(new Chip(text(language, "onboarding.chip.nothingChanged"), OnboardingRules.ENOUGH));
            default -> {}
        }
        boolean requiredKnown = OnboardingField.REQUIRED.stream().allMatch(state::known);
        if (!step.summary() && requiredKnown && !OnboardingState.ASK_CHANGES.equals(step.kind()) && !OnboardingState.ASK_CONSENT.equals(step.kind())) {
            chips.add(new Chip(text(language, "onboarding.chip.enough"), OnboardingRules.ENOUGH));
        }
        return chips;
    }

    /** Hinweise zu den Annahmen (FA-ONB-04: „Ich gehe von Einsteiger aus“). */
    List<String> assumptions(String language, List<OnboardingField> assumed, OnboardingState state) {
        List<String> notices = new ArrayList<>();
        for (OnboardingField field : assumed) {
            notices.add(text(language, "onboarding.notice.assumption", fieldLabel(language, field), value(language, field, state.field(field).value)));
        }
        return notices;
    }

    /** Zusammenfassung aus dem Feldstand: bekannte Felder, Annahmen gekennzeichnet, Einschränkungen nur mit Einwilligung. */
    String summary(String language, OnboardingState state) {
        StringBuilder text = new StringBuilder(text(language, "onboarding.summary.intro")).append("\n\n");
        for (OnboardingField field : OnboardingField.values()) {
            Field value = state.fields.get(field.wire());
            if (value == null || !value.known() || empty(field, value.value)) {
                continue;
            }
            text.append("- **").append(fieldLabel(language, field)).append(":** ").append(value(language, field, value.value));
            if (OnboardingState.ASSUMED.equals(value.status)) {
                text.append(" (").append(text(language, "onboarding.summary.assumed")).append(')');
            }
            text.append('\n');
        }
        return text.append('\n').append(text(language, "onboarding.summary.outro")).toString();
    }

    /** Ohne Inhalt (z. B. keine Vorlieben): in der Zusammenfassung nur, wenn es eine Aussage ist. */
    private static boolean empty(OnboardingField field, Object value) {
        if (value == null) {
            return true;
        }
        if (value instanceof List<?> list) {
            return list.isEmpty();
        }
        if (field == OnboardingField.EXCLUSIONS && value instanceof Map<?, ?> map) {
            return isEmptyList(map.get("exercises")) && isEmptyList(map.get("unresolved"));
        }
        return false;
    }

    private static boolean isEmptyList(Object value) {
        return !(value instanceof List<?> list) || list.isEmpty();
    }

    /** Anzeige eines Werts. */
    String value(String language, OnboardingField field, Object value) {
        if (value == null) {
            return text(language, "onboarding.value.none");
        }
        return switch (field) {
            case GOAL, SECONDARY_GOAL -> goal(language, String.valueOf(value));
            case EXPERIENCE -> text(language, "onboarding.value.experience." + value);
            case DAYS_PER_WEEK -> text(language, "onboarding.value.days", value);
            case SESSION_MINUTES -> text(language, "onboarding.value.minutes", value);
            case TRAINING_YEARS -> text(language, "onboarding.value.years", value);
            case LOCATION_DETECTION, AUTO_UPDATE -> text(language, Boolean.TRUE.equals(value) ? "onboarding.value.yes" : "onboarding.value.no");
            case PREFERRED_DAYS -> join(value, day -> text(language, "onboarding.value.weekday." + day));
            case GYM -> value instanceof Map<?, ?> gym && gym.get("name") != null ? String.valueOf(gym.get("name")) : text(language, "onboarding.value.gym.none");
            case LIMITATIONS -> {
                if (value instanceof Map<?, ?> limitation && limitation.get("bodyAreas") instanceof List<?> areas && !areas.isEmpty()) {
                    yield join(areas, area -> text(language, "onboarding.value.body_area." + area));
                }
                if (value instanceof Map<?, ?> limitation && limitation.get("note") != null && !String.valueOf(limitation.get("note")).isBlank()) {
                    // ohne erkannten Körperbereich als Freitext (nur mit Einwilligung im Feldstand)
                    yield String.valueOf(limitation.get("note"));
                }
                yield text(language, "onboarding.value.none");
            }
            case PREFERENCES -> {
                if (!(value instanceof Map<?, ?> preferences)) {
                    yield text(language, "onboarding.value.none");
                }
                List<String> parts = new ArrayList<>();
                String favorites = names(preferences.get("favorites"));
                String disliked = names(preferences.get("disliked"));
                if (!favorites.isEmpty()) {
                    parts.add(text(language, "onboarding.value.favorites", favorites));
                }
                if (!disliked.isEmpty()) {
                    parts.add(text(language, "onboarding.value.disliked", disliked));
                }
                yield parts.isEmpty() ? text(language, "onboarding.value.none") : String.join("; ", parts);
            }
            case EXCLUSIONS -> {
                if (!(value instanceof Map<?, ?> exclusions)) {
                    yield text(language, "onboarding.value.none");
                }
                List<String> all = new ArrayList<>();
                String resolved = names(exclusions.get("exercises"));
                if (!resolved.isEmpty()) {
                    all.add(resolved);
                }
                String open = names(exclusions.get("unresolved"));
                if (!open.isEmpty()) {
                    all.add(open);
                }
                yield all.isEmpty() ? text(language, "onboarding.value.none") : String.join(", ", all);
            }
            case NOTES -> join(value, String::valueOf);
        };
    }

    String goal(String language, String goal) {
        return text(language, "onboarding.value.goal." + goal);
    }

    private static String join(Object value, java.util.function.Function<Object, String> label) {
        if (!(value instanceof List<?> list)) {
            return String.valueOf(value);
        }
        List<String> parts = new ArrayList<>();
        list.forEach(item -> parts.add(label.apply(item)));
        return String.join(", ", parts);
    }

    /** Namen aus Einträgen {@code {id, name}} oder einfachen Namen. */
    private static String names(Object value) {
        if (!(value instanceof List<?> list)) {
            return "";
        }
        List<String> names = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof Map<?, ?> entry && entry.get("name") != null) {
                names.add(String.valueOf(entry.get("name")));
            } else if (item != null) {
                names.add(String.valueOf(item));
            }
        }
        return String.join(", ", names);
    }
}

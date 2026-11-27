package app.gymprint.ai.tool;

import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * Deterministische Weiche für Planwünsche (#100, docs/02 §3.7.3, Port von LOCALlift {@code isPlanRequest}): Verlangt
 * eine Nachricht genau einen neuen Plan, ruft die Agentenschleife {@code generate_workout_plan} vor dem ersten
 * Modellaufruf selbst auf. Fragen („warum“, „wie oft“, „what do you think“) und Tipps sind keine Planwünsche; nennt die
 * Nachricht mehrere Splits (Push, Pull, Beine), entscheidet das Modell und ruft das Werkzeug je Plan auf (FA-AI-04).
 * Deutsch und Englisch, Testtabelle in {@code PlanRequestsTest}.
 */
public final class PlanRequests {

    private static final Pattern EXCLUDED = Pattern.compile(
        "\\b(tipps?|tips?|warum|wieso|weshalb|wie oft|wie viele?|wie lange|erklär\\w*|was hältst|was denkst|" +
            "why|how often|how many|how much|how long|explain\\w*|what do you think|is my|ist mein)\\b"
    );

    /** Splits, die je einen eigenen Plan ergeben (auch in {@link PlanGenerator}). */
    static final List<Pattern> SPLITS = List.of(
        Pattern.compile("\\bpush\\b"),
        Pattern.compile("\\bpull\\b"),
        Pattern.compile("beintag|\\bbeine?\\b|\\blegs?\\b|leg[ -]?day"),
        Pattern.compile("oberkörper|upper[ -]?body|\\bupper\\b"),
        Pattern.compile("unterkörper|lower[ -]?body|\\blower\\b")
    );

    private static final Pattern CREATE = Pattern.compile(
        "\\b(erstell|mach|bau|generier|schreib|stell|zusammenstell|entwirf|entwerf)\\w*|\\bplanen?\\b|\\bgib mir\\b|\\bich (brauche|möchte|will|hätte gerne?)\\b|" +
            "\\b(create|make|build|generate|write|design|put together)\\b|\\bplan (me|a|an|my)\\b|\\bgive me\\b|\\bi (need|want|would like)\\b|\\bi'd like\\b"
    );

    private static final Pattern PLAN = Pattern.compile(
        "plan|workout|training\\b|trainingseinheit|routine|\\w+-?tag\\b|\\btag für\\b|\\bsession\\b|\\bday\\b"
    );

    private PlanRequests() {}

    /** Verlangt die Nachricht genau einen neuen Plan? */
    public static boolean isPlanRequest(String message) {
        if (message == null || message.isBlank()) {
            return false;
        }
        String text = message.toLowerCase(Locale.ROOT);
        if (EXCLUDED.matcher(text).find()) {
            return false;
        }
        if (splitCount(text) > 1) {
            return false;
        }
        return CREATE.matcher(text).find() && PLAN.matcher(text).find();
    }

    /** So viele verschiedene Splits nennt der (kleingeschriebene) Text. */
    static int splitCount(String lowerCase) {
        return (int) SPLITS.stream().filter(split -> split.matcher(lowerCase).find()).count();
    }
}

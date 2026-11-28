package app.gymprint.ai.service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Feldstand eines Erstgesprächs als JSON ({@code onboarding_conversation.state}, #111, docs/02 §3.7.14). Gesundheitsangaben
 * stehen hier nur mit Einwilligung; ohne sie nur die Position der Stelle in der gespeicherten Nachricht
 * ({@link Passage}), damit der Server sie bei Ablehnung schwärzen oder bei Einwilligung übernehmen kann.
 */
final class OnboardingState {

    /** Status eines Felds. */
    static final String MISSING = "missing";
    static final String RECOGNIZED = "recognized";
    static final String UNCERTAIN = "uncertain";
    static final String CONFIRMED = "confirmed";
    /** Gesundheitsangabe erkannt, aber ohne Einwilligung: weder Wert noch Zitat. */
    static final String CONSENT_NEEDED = "consent_needed";
    /** Pflichtfeld nach zweiter Nachfrage mit genannter Annahme (FA-ONB-04). */
    static final String ASSUMED = "assumed";

    /** Einwilligung zu Gesundheitsangaben im Gespräch. */
    static final String CONSENT_OPEN = "open";
    static final String CONSENT_GRANTED = "granted";
    static final String CONSENT_DECLINED = "declined";

    /** Art der offenen Frage. */
    static final String ASK_OPEN = "open";
    static final String ASK_FIELD = "field";
    static final String ASK_CONFIRM = "confirm";
    static final String ASK_CONTRADICTION = "contradiction";
    static final String ASK_CONSENT = "consent";
    static final String ASK_GYM_CHOICE = "gym_choice";
    static final String ASK_CHANGES = "changes";
    static final String ASK_SUMMARY = "summary";

    /** Felder nach {@link OnboardingField#wire()}. */
    public Map<String, Field> fields = new LinkedHashMap<>();

    /** Frage, auf die die nächste Antwort eingeht; {@code null} vor der Begrüßung. */
    public Question pending;

    public List<Contradiction> contradictions = new ArrayList<>();

    /** Stellen mit Gesundheitsangaben, solange die Einwilligung offen ist. */
    public List<Passage> passages = new ArrayList<>();

    /** {@code null}, {@link #CONSENT_OPEN}, {@link #CONSENT_GRANTED} oder {@link #CONSENT_DECLINED}. */
    public String consent;

    /** Felder mit Annahme, in der Reihenfolge, in der sie entstanden. */
    public List<String> assumptions = new ArrayList<>();

    /** Gerade bearbeitete Antwort (zwischen Absenden und Ende des Laufs). */
    public Turn turn;

    /** Rückfragen bisher (ohne Begrüßung und Zusammenfassung), höchstens etwa zehn (FA-ONB-07). */
    public int questions;

    /** Kennzahlen: Antworten, davon gesprochen, Korrekturen in der Zusammenfassung. */
    public int answers;

    public int audioAnswers;

    public int corrections;

    /** Hinweis für den Anfang der nächsten Antwort (z. B. „Ich verwende die Angabe nicht.“). */
    public List<String> notices = new ArrayList<>();

    Field field(OnboardingField key) {
        return fields.computeIfAbsent(key.wire(), k -> new Field());
    }

    boolean known(OnboardingField key) {
        Field field = fields.get(key.wire());
        return field != null && field.known();
    }

    /** Ein Feld: Status, Wert, Sicherheit, Zitat und wie oft gefragt. */
    static final class Field {

        public String status = MISSING;
        public Object value;
        public Double confidence;
        public String quote;
        public int asked;
        /** Wert stammt aus diesem Gespräch (nicht vorbelegt); nur solche schreibt die Bestätigung. */
        public boolean changed;

        boolean known() {
            return RECOGNIZED.equals(status) || CONFIRMED.equals(status) || ASSUMED.equals(status);
        }

        void set(Object value, Double confidence, String quote, String status) {
            this.value = value;
            this.confidence = confidence;
            this.quote = quote;
            this.status = status;
            this.changed = true;
        }

        void clear() {
            this.value = null;
            this.confidence = null;
            this.quote = null;
            this.status = MISSING;
        }
    }

    /** Offene Frage: Art, Feld (oder Art des Widerspruchs) und Antwortvorschläge. */
    static final class Question {

        public String kind;
        public String field;
        public List<Chip> chips = new ArrayList<>();

        Question() {}

        Question(String kind, String field, List<Chip> chips) {
            this.kind = kind;
            this.field = field;
            this.chips = new ArrayList<>(chips);
        }
    }

    /** Antwortvorschlag: Anzeigetext und Wert. */
    static final class Chip {

        public String label;
        public String value;

        Chip() {}

        Chip(String label, String value) {
            this.label = label;
            this.value = value;
        }
    }

    /** Widerspruch nach fester Regel: {@code availability} oder {@code goals}. */
    static final class Contradiction {

        static final String AVAILABILITY = "availability";
        static final String GOALS = "goals";

        public String kind;
        /** Bei {@link #GOALS} die beiden Ziele, bei {@link #AVAILABILITY} Tage, Minuten und genannte Wochenminuten. */
        public List<String> values = new ArrayList<>();
        public int asked;

        Contradiction() {}

        Contradiction(String kind, List<String> values) {
            this.kind = kind;
            this.values = new ArrayList<>(values);
        }
    }

    /** Stelle einer Gesundheitsangabe in einer gespeicherten Nachricht (nur Position, kein Inhalt). */
    static final class Passage {

        public String messageId;
        public int start;
        public int end;

        Passage() {}

        Passage(String messageId, int start, int end) {
            this.messageId = messageId;
            this.start = start;
            this.end = end;
        }
    }

    /** Antwort in Bearbeitung: Art ({@code message}, {@code consent_granted}, {@code consent_declined}), Nachricht. */
    static final class Turn {

        static final String MESSAGE = "message";
        static final String CONSENT_GRANTED = "consent_granted";
        static final String CONSENT_DECLINED = "consent_declined";

        public String kind;
        public String messageId;
        /** Gewählter Antwortvorschlag (Wert), sonst {@code null}. */
        public String chip;

        Turn() {}

        Turn(String kind, String messageId, String chip) {
            this.kind = kind;
            this.messageId = messageId;
            this.chip = chip;
        }
    }
}

package app.gymprint.ai.anonymization;

import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.util.StringUtils;

/**
 * Was die Anonymisierung über die Person eines Laufs wissen muss (#97), nur im Speicher und nur, um es zu
 * <em>entfernen</em>: Name, E-Mail, Gyms, Anbieter, Adressen und Orte werden in jeder Anfrage maskiert, Texte aus dem
 * Kontrahenten-Modus sperren die Anfrage (FA-RIVAL-23). Dazu die Grundlagen fürs Vergröbern (Sprache, Zeitzone) und die
 * Einwilligung für Gesundheitsangaben.
 *
 * @param ownerId die Person; {@code null} bei Läufen ohne Person (Verbindungstest)
 * @param identity zu maskierende Angaben mit ihrer Art
 * @param excludedTexts Texte, die nie in einer Anfrage stehen dürfen
 */
public record AiSubject(UUID ownerId, String language, ZoneId zone, boolean healthConsent, Map<String, MaskKind> identity, Set<String> excludedTexts) {

    /** Standardzone, solange kein Gerät eine gemeldet hat. */
    static final ZoneId DEFAULT_ZONE = ZoneOffset.UTC;

    public AiSubject {
        language = "en".equals(language) ? "en" : "de";
        zone = zone == null ? DEFAULT_ZONE : zone;
        identity = Map.copyOf(identity);
        excludedTexts = Set.copyOf(excludedTexts);
    }

    public static Builder builder(UUID ownerId) {
        return new Builder(ownerId);
    }

    /** Sammelt die Angaben aus den {@link AiSubjectSource}s; leere Werte werden ignoriert. */
    public static final class Builder {

        /** Kürzere Teile eines Namens wären zu oft gewöhnliche Wörter. */
        private static final int MIN_PART = 2;

        private final UUID ownerId;
        private final Map<String, MaskKind> identity = new LinkedHashMap<>();
        private final Set<String> excluded = new LinkedHashSet<>();
        private String language;
        private ZoneId zone;
        private boolean healthConsent;

        private Builder(UUID ownerId) {
            this.ownerId = ownerId;
        }

        public UUID ownerId() {
            return ownerId;
        }

        /** Anzeigename oder Name aus dem Konto: ganz und jeder Teil für sich. */
        public Builder name(String name) {
            if (StringUtils.hasText(name)) {
                add(name.strip(), MaskKind.NAME);
                for (String word : name.strip().split("\\s+")) {
                    add(word, MaskKind.NAME);
                    for (String part : word.split("-")) {
                        add(part, MaskKind.NAME);
                    }
                }
            }
            return this;
        }

        /** E-Mail-Adresse und ihr Teil vor dem @ (enthält oft den Namen). */
        public Builder email(String email) {
            if (StringUtils.hasText(email)) {
                add(email.strip(), MaskKind.EMAIL);
                int at = email.indexOf('@');
                if (at > 2) {
                    add(email.substring(0, at).strip(), MaskKind.NAME);
                }
            }
            return this;
        }

        public Builder gym(String name) {
            return add(name, MaskKind.GYM);
        }

        public Builder provider(String name) {
            return add(name, MaskKind.PROVIDER);
        }

        public Builder address(String street) {
            return add(street, MaskKind.ADDRESS);
        }

        /** Ort oder Postleitzahl. */
        public Builder place(String place) {
            return add(place, MaskKind.PLACE);
        }

        /** Text aus dem Kontrahenten-Modus (Mitteilung, Reaktion): darf in keiner Anfrage stehen. */
        public Builder exclude(String text) {
            if (StringUtils.hasText(text) && text.strip().length() >= 4) {
                excluded.add(text.strip().toLowerCase(Locale.ROOT));
            }
            return this;
        }

        public Builder language(String language) {
            if (language != null) {
                this.language = language.toLowerCase(Locale.ROOT);
            }
            return this;
        }

        public Builder zone(ZoneId zone) {
            if (zone != null) {
                this.zone = zone;
            }
            return this;
        }

        /** Einwilligung für Gesundheitsangaben (Modul {@code profile}); ohne bleibt es aus. */
        public Builder healthConsent(boolean consent) {
            this.healthConsent = consent;
            return this;
        }

        private Builder add(String term, MaskKind kind) {
            if (StringUtils.hasText(term) && term.strip().length() >= MIN_PART) {
                // Die erste Art gewinnt (z. B. bleibt ein Gym-Name ein Gym, auch wenn der Ort gleich heißt)
                identity.putIfAbsent(term.strip(), kind);
            }
            return this;
        }

        public AiSubject build() {
            return new AiSubject(ownerId, language, zone, healthConsent, identity, excluded);
        }
    }
}

package app.gymprint.ai.anonymization;

import java.util.UUID;

/**
 * Liefert Angaben zur Person eines Laufs, damit die Anonymisierung sie entfernen kann (#97). Weitere Module hängen sich
 * hier ein, ohne dass {@code ai} sie liest: z. B. das Fitnessprofil die Einwilligung für Gesundheitsangaben, der
 * Kontrahenten-Modus die Texte seiner Mitteilungen und Reaktionen ({@link AiSubject.Builder#exclude}).
 */
public interface AiSubjectSource {
    void contribute(UUID ownerId, AiSubject.Builder subject);
}

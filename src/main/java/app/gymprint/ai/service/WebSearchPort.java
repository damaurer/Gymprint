package app.gymprint.ai.service;

import java.util.List;

/**
 * Websuche für das Werkzeug {@code search_exercise_web} (#102, E-53, ADR 0075). Die Anfrage ist schon gebaut (nur der
 * Übungsname und feste Zusatzbegriffe, keine Angaben zur Person, FA-EXER-15); der Adapter ruft nur seinen Suchdienst
 * auf, nie Adressen aus Treffern oder Modellargumenten (docs/02 §3.7.7a Punkt 7).
 */
public interface WebSearchPort {
    /** Ein Treffer: Adresse ({@code https}), Titel und Text der Trefferseite, auf die Länge aus der Konfiguration gekürzt. */
    record Hit(String url, String title, String text) {}

    /** Steht ein Suchdienst zur Verfügung? */
    boolean available();

    /**
     * @param language {@code de} oder {@code en}
     * @param limit höchstens so viele Treffer
     * @throws WebSearchUnavailableException Suchdienst nicht erreichbar oder Antwort unbrauchbar (ohne Inhalt)
     */
    List<Hit> search(String query, String language, int limit);
}

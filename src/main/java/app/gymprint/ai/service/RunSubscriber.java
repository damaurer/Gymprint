package app.gymprint.ai.service;

/**
 * Eine Verbindung zum Ereignisstrom eines Laufs (#98), z. B. ein {@code SseEmitter}. Senden blockiert den Lauf nie:
 * Die Umsetzung puffert und trennt eine Verbindung, die nicht mehr mitkommt (der Client verbindet neu und erhält den
 * gespeicherten Stand).
 */
public interface RunSubscriber {
    /** Nimmt ein Ereignis an; {@code false}, wenn die Verbindung nicht mehr besteht. */
    boolean offer(RunEvent event);

    /** Kommentarzeile gegen Zeitlimits in Proxys; {@code false}, wenn die Verbindung nicht mehr besteht. */
    boolean heartbeat();

    /** Beendet die Verbindung nach dem letzten Ereignis. */
    void complete();

    /**
     * Die Verbindung besteht noch, soweit bekannt (z. B. kein Schreibfehler); entscheidet über den Push „Antwort ist
     * fertig“, wenn der Client mitten im Strom verschwunden ist.
     */
    default boolean connected() {
        return true;
    }

    /** Sieht Debug-Ereignisse (Administrator). */
    boolean admin();
}

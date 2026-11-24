package app.gymprint.web.ratelimit;

/** Worauf sich eine Ratenbegrenzung bezieht. */
public enum RateLimitKey {
    /** Je angemeldeter Person ({@code sub}); ohne Anmeldung je Client-Adresse. */
    USER,
    /** Je Client-Adresse (hinter dem Reverse Proxy aus {@code X-Forwarded-For}, siehe {@code server.forward-headers-strategy}). */
    IP,
    /** Ein gemeinsamer Zähler für alle, z. B. für teure Aufrufe externer Dienste. */
    GLOBAL,
}

package app.gymprint.ai.service;

/** Suchdienst nicht eingerichtet, nicht erreichbar oder mit unbrauchbarer Antwort; {@code reason} ist ein fester Schlüssel. */
public class WebSearchUnavailableException extends RuntimeException {

    private final String reason;

    public WebSearchUnavailableException(String reason) {
        super("web search unavailable: " + reason);
        this.reason = reason;
    }

    public String reason() {
        return reason;
    }
}

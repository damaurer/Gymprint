package app.gymprint.ai.service;

import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Websuche des Trainers (#102, ADR 0075, docs/03 „KI-Trainer“): eigene Suchschnittstelle im JSON-Format von SearXNG.
 *
 * @param url Adresse des Suchdienstes; leer = keine Websuche (das Werkzeug antwortet {@code web_search_unavailable})
 * @param timeout Zeitlimit je Anfrage
 * @param maxResults höchstens so viele Treffer (Obergrenze 5, docs/02 §3.7.7a Punkt 2)
 * @param maxChars Text je Treffer höchstens so lang
 * @param maxSearchesPerRun Suchen je Agentenlauf (FA-EXER-15: höchstens zwei)
 */
@ConfigurationProperties(prefix = "gymprint.ai.web-search")
public record WebSearchProperties(
    URI url,
    @DefaultValue("5s") Duration timeout,
    @DefaultValue("5") int maxResults,
    @DefaultValue("800") int maxChars,
    @DefaultValue("2") int maxSearchesPerRun
) {
    public WebSearchProperties {
        maxResults = Math.max(1, Math.min(5, maxResults));
        maxChars = Math.max(100, Math.min(2000, maxChars));
        maxSearchesPerRun = Math.max(0, Math.min(2, maxSearchesPerRun));
    }

    public boolean enabled() {
        return url != null && !url.toString().isBlank();
    }
}

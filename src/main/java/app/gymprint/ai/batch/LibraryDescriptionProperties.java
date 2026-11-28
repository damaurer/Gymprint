package app.gymprint.ai.batch;

import java.nio.file.Path;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Stapellauf für fehlende Beschreibungen (#104, Profil {@code batch}, docs/03).
 *
 * @param input Übungsdatei
 * @param output neue Fassung (Standard: dieselbe Datei)
 * @param state Stand je Übung zum Fortsetzen (eine JSON-Zeile je Übung)
 * @param report Bericht als Markdown für den Pull Request
 * @param limit höchstens so viele Übungen mit Modellaufruf (0 = alle; 20 für die Stichprobe)
 * @param ratePerMinute höchstens so viele Aufrufe je Minute (TNFA-03, Ratenlimit des Anbieters)
 * @param priceInputPerMillion Preis je 1 Mio. Eingabe-Tokens für die Kostenschätzung
 * @param priceOutputPerMillion Preis je 1 Mio. Ausgabe-Tokens
 * @param estimate nur schätzen, kein Modellaufruf
 */
@ConfigurationProperties(prefix = "gymprint.description-batch")
public record LibraryDescriptionProperties(
    @DefaultValue("docs/daten/uebungen-grundbestand.json") Path input,
    Path output,
    @DefaultValue(".description-batch/state.jsonl") Path state,
    @DefaultValue(".description-batch/report.md") Path report,
    @DefaultValue("0") int limit,
    @DefaultValue("30") int ratePerMinute,
    @DefaultValue("0") double priceInputPerMillion,
    @DefaultValue("0") double priceOutputPerMillion,
    @DefaultValue("false") boolean estimate
) {}

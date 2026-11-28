package app.gymprint.ai.batch;

import app.gymprint.ai.batch.LibraryDescriptionBatch.Options;
import app.gymprint.ai.batch.LibraryDescriptionBatch.Sample;
import app.gymprint.ai.batch.LibraryDescriptionBatch.Summary;
import java.util.Locale;

/** Bericht eines Stapellaufs als Markdown für den Pull Request (#104): Zahlen, Tokens, Kosten und Stichproben. */
final class LibraryDescriptionReport {

    private LibraryDescriptionReport() {}

    static String markdown(Summary summary, Options options) {
        StringBuilder out = new StringBuilder();
        out.append(options.estimate() ? "## Schätzung des Stapellaufs\n\n" : "## Stapellauf Übungsbeschreibungen\n\n");
        out.append("| | |\n|---|---|\n");
        row(out, "Übungen mit fehlender Beschreibung", summary.candidates());
        if (!options.estimate()) {
            row(out, "in diesem Lauf bearbeitet", summary.processed());
            row(out, "davon übersetzt", summary.translated());
            row(out, "davon verfasst", summary.generated());
            row(out, "davon „unsicher“ (Prüfliste)", summary.ambiguous());
            row(out, "davon Prüfung nicht bestanden (Prüfliste)", summary.failed());
            row(out, "aus früherem Lauf übernommen", summary.reused());
        }
        row(out, "noch offen", summary.remaining());
        row(out, options.estimate() ? "geplante Aufrufe (ohne zweite Versuche)" : "Aufrufe", summary.calls());
        row(out, options.estimate() ? "Tokens Eingabe (geschätzt)" : "Tokens Eingabe", summary.promptTokens());
        row(out, options.estimate() ? "Tokens Ausgabe (geschätzt)" : "Tokens Ausgabe", summary.completionTokens());
        out.append("| Preis je 1 Mio. Tokens (Eingabe / Ausgabe) | ")
            .append(money(options.priceInputPerMillion()))
            .append(" / ")
            .append(money(options.priceOutputPerMillion()))
            .append(" |\n");
        if (!options.estimate()) {
            out.append("| Kosten dieses Laufs | ").append(money(summary.cost())).append(" |\n");
        }
        out.append("| Kosten für alle (hochgerechnet) | ").append(money(summary.estimatedCostAll())).append(" |\n");
        if (!summary.samples().isEmpty()) {
            out.append("\n### Stichproben\n");
            for (Sample sample : summary.samples()) {
                out.append("\n**").append(sample.name()).append("** (`").append(sample.slug()).append("`, Quelle ").append(sample.source()).append(")\n\n");
                LibraryDescriptionBatch.Outcome outcome = sample.outcome();
                if (outcome.de() != null) {
                    out.append("- de (").append(outcome.de().origin().fileValue()).append("): ").append(outcome.de().text()).append('\n');
                }
                if (outcome.en() != null) {
                    out.append("- en (").append(outcome.en().origin().fileValue()).append("): ").append(outcome.en().text()).append('\n');
                }
                if (outcome.gap() != null) {
                    out.append("- Lücke: ").append(outcome.gap().fileValue());
                    if (!outcome.failed().isEmpty()) {
                        out.append(" (").append(String.join(", ", outcome.failed())).append(')');
                    }
                    out.append('\n');
                }
            }
        }
        return out.toString();
    }

    private static void row(StringBuilder out, String label, long value) {
        out.append("| ").append(label).append(" | ").append(String.format(Locale.GERMANY, "%,d", value)).append(" |\n");
    }

    private static String money(double value) {
        return String.format(Locale.GERMANY, "%.2f $", value);
    }
}

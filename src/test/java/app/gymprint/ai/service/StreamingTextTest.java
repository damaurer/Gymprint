package app.gymprint.ai.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import org.junit.jupiter.api.Test;

/** {@link StreamingText} (#98): Platzhalter über Teilgrenzen hinweg zurücksetzen, ohne Text zu verlieren. */
class StreamingTextTest {

    private final Map<String, String> labels = Map.of("P1", "Oberkörper A");

    private String restore(String text) {
        String result = text;
        for (Map.Entry<String, String> label : labels.entrySet()) {
            result = result.replaceAll("(?<![\\p{L}\\p{N}])" + label.getKey() + "(?![\\p{L}\\p{N}])", label.getValue());
        }
        return result;
    }

    @Test
    void holdsBackAWordUntilItIsComplete() {
        StreamingText text = new StreamingText(this::restore);
        StringBuilder out = new StringBuilder();
        out.append(text.push("Dein Plan "));
        out.append(text.push("P"));
        assertThat(out).hasToString("Dein Plan ");
        out.append(text.push("1 passt"));
        assertThat(out).hasToString("Dein Plan Oberkörper A ");
        out.append(text.push(" gut."));
        out.append(text.flush());
        assertThat(out).hasToString("Dein Plan Oberkörper A passt gut.");
    }

    @Test
    void doesNotReplaceInsideLongerWords() {
        StreamingText text = new StreamingText(this::restore);
        String out = text.push("XP1") + text.push("0 und P12 ") + text.flush();
        assertThat(out).isEqualTo("XP10 und P12 ");
    }

    @Test
    void emptyPartsChangeNothing() {
        StreamingText text = new StreamingText(this::restore);
        assertThat(text.push(null)).isEmpty();
        assertThat(text.push("")).isEmpty();
        assertThat(text.flush()).isEmpty();
    }
}

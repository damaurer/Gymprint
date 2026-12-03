package app.gymprint.ai.service;

import org.springframework.ai.chat.metadata.Usage;

/**
 * Tokens eines Modellaufrufs nach Art (#254): Eingabe ohne Cache, Cache-Schreiben, Cache-Treffer und Ausgabe (bei Claude
 * mit den Denk-Tokens). Spring AI zählt Cache-Anteile in {@link Usage#getPromptTokens()} mit; sie werden hier
 * herausgerechnet, damit jede Art ihren eigenen Preis bekommt.
 */
public record AiTokens(long input, long cacheWrite, long cacheRead, long output) {
    public static final AiTokens NONE = new AiTokens(0, 0, 0, 0);

    public AiTokens {
        input = Math.max(0, input);
        cacheWrite = Math.max(0, cacheWrite);
        cacheRead = Math.max(0, cacheRead);
        output = Math.max(0, output);
    }

    /** Aus den Angaben des Anbieters; ohne Angaben {@link #NONE}. */
    public static AiTokens of(Usage usage) {
        if (usage == null) {
            return NONE;
        }
        long prompt = usage.getPromptTokens() == null ? 0 : usage.getPromptTokens();
        long completion = usage.getCompletionTokens() == null ? 0 : usage.getCompletionTokens();
        long read = usage.getCacheReadInputTokens() == null ? 0 : usage.getCacheReadInputTokens();
        long write = usage.getCacheWriteInputTokens() == null ? 0 : usage.getCacheWriteInputTokens();
        return new AiTokens(prompt - read - write, write, read, completion);
    }

    /** Alle Eingabe-Tokens (mit Cache), wie bisher als „prompt“ gezählt. */
    public long prompt() {
        return input + cacheWrite + cacheRead;
    }

    public boolean isEmpty() {
        return input == 0 && cacheWrite == 0 && cacheRead == 0 && output == 0;
    }

    public AiTokens plus(AiTokens other) {
        return new AiTokens(input + other.input, cacheWrite + other.cacheWrite, cacheRead + other.cacheRead, output + other.output);
    }
}

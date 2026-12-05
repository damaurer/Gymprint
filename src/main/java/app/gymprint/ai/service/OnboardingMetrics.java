package app.gymprint.ai.service;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;

/**
 * Kennzahlen des Erstgesprächs (#111, docs/02 §3.7.14 „Eigene Metriken“), ohne Inhalte und ohne Person:
 * {@code gymprint.onboarding.started} ({@code repeated}), {@code gymprint.onboarding.finished} ({@code outcome}
 * {@code confirmed}/{@code cancelled}: Abbruchquote), {@code gymprint.onboarding.questions} (Rückfragen bis zur
 * Zusammenfassung bzw. Bestätigung), {@code gymprint.onboarding.answers} ({@code input} {@code text}/{@code audio}:
 * Anteil Audio) und {@code gymprint.onboarding.corrections} (Korrekturen in der Zusammenfassung je Bestätigung).
 */
@Component
class OnboardingMetrics {

    private final ObjectProvider<MeterRegistry> meters;

    OnboardingMetrics(ObjectProvider<MeterRegistry> meters) {
        this.meters = meters;
    }

    void started(boolean repeated) {
        counter("gymprint.onboarding.started", "Begonnene Erstgespräche", "repeated", Boolean.toString(repeated));
    }

    void answer(boolean audio) {
        counter("gymprint.onboarding.answers", "Antworten im Erstgespräch", "input", audio ? "audio" : "text");
    }

    void summary(int questions) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            DistributionSummary.builder("gymprint.onboarding.questions").description("Rückfragen bis zur Zusammenfassung").register(registry).record(questions);
        }
    }

    void finished(String outcome, int corrections) {
        counter("gymprint.onboarding.finished", "Beendete Erstgespräche", "outcome", outcome);
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null && "confirmed".equals(outcome)) {
            DistributionSummary.builder("gymprint.onboarding.corrections").description("Korrekturen in der Zusammenfassung je Bestätigung").register(registry).record(corrections);
        }
    }

    private void counter(String name, String description, String tag, String value) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder(name).description(description).tag(tag, value).register(registry).increment();
        }
    }
}

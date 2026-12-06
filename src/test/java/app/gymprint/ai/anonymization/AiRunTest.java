package app.gymprint.ai.anonymization;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import app.gymprint.ai.domain.AiTask;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.EnumSet;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

/** Bausteine der Anonymisierung (#97): Platzhalter, Vergröbern, Freitext, Kontrahenten-Texte. */
class AiRunTest {

    /** Heute ist Freitag, 27.11.2026 (UTC). */
    static final Clock CLOCK = Clock.fixed(Instant.parse("2026-11-27T10:00:00Z"), ZoneOffset.UTC);
    static final JsonMapper JSON = JsonMapper.builder().build();
    static final AiAnonymizer ANONYMIZER = new AiAnonymizer(List.of(), CLOCK, JSON);

    private static AiRun run(AiSubject subject) {
        return ANONYMIZER.forSubject(subject, AiTask.CHAT);
    }

    private static AiRun canary() {
        return run(AiCanary.subject());
    }

    @Test
    void theCanaryLeavesNoMarker() {
        AiRun run = canary();
        String sent = run.scrub(AiCanary.prompt(run));

        assertThat(AiCanary.leaks(List.of(sent), run.today())).isEmpty();
        assertThat(sent)
            .contains("Ich heiße [Name]")
            .contains("Jahrgang 35–44")
            .contains("[E-Mail]")
            .contains("[Telefon]")
            .contains("[Gym]")
            .contains("[Anbieter]")
            .contains("[Adresse]")
            .contains("vor 3 Tagen")
            .contains("Konto [ID]")
            .contains("Plan P1 (intern P1)")
            .contains("[URL]")
            .contains("[IBAN]");
    }

    @Test
    void freeTextIsMaskedWithoutKnowingThePerson() {
        AiRun run = run(AiSubject.builder(null).build());
        String text =
            "Schreib an lena.schmidt@example.org oder ruf 0151 2345678 bzw. +49 (30) 1234567 an. " +
            "Wir wohnen Hauptstraße 5a, 10115 Berlin, oder Am Markt 3. Mehr unter www.example.org/lena. " +
            "IBAN DE89370400440532013000. Mein Trainer heißt Tobias Becker, meine Freundin Anna Weber kommt mit.";

        String masked = run.scrub(text);

        assertThat(masked)
            .doesNotContain("lena")
            .doesNotContain("2345678")
            .doesNotContain("1234567")
            .doesNotContain("Hauptstraße")
            .doesNotContain("10115")
            .doesNotContain("Markt 3")
            .doesNotContain("example.org")
            .doesNotContain("DE89")
            .doesNotContain("Tobias")
            .doesNotContain("Becker")
            .doesNotContain("Anna")
            .doesNotContain("Weber");
        assertThat(masked).contains("[E-Mail]", "[Telefon]", "[Adresse]", "[URL]", "[IBAN]", "[Name]");
    }

    @Test
    void trainingTextStaysAsItIs() {
        AiRun run = run(AiSubject.builder(null).build());
        String text =
            "3 × 10 Kniebeuge mit 80 kg, Pause 90 s, dann Arnold Press und Jumping Jacks. 12 10 8 6 Wiederholungen. " +
            "Heute 10000 Schritte, Satz 2 bei RPE 8, Training 3 von 4, Version 2.0.3, Max. 100 kg, Scott-Curls.";
        assertThat(run.scrub(text)).isEqualTo(text);
    }

    @Test
    void theOwnNameAndGymsAreMaskedEverywhere() {
        AiRun run = run(AiSubject.builder(UUID.randomUUID()).name("Kim Okafor-Lindqvist").email("kim@post.example").gym("Eisenwerk").place("Kleinkleckersdorf").build());
        String masked = run.scrub("kim okafor-lindqvist trainiert im EISENWERK in Kleinkleckersdorf; Kim mag Okafor-Lindqvist nicht.");
        assertThat(masked).isEqualTo("[Name] trainiert im [Gym] in [Ort]; [Name] mag [Name] nicht.");
    }

    @Test
    void genitiveFormsOfTheOwnNameAreMaskedButShortNamesStayExact() {
        AiRun run = run(AiSubject.builder(UUID.randomUUID()).name("Quirinus Zabelkamp").name("Da Silva").gym("Eisenwerk").build());
        assertThat(run.scrub("Zabelkamps Plan, Quirinus’ Ziel, im Eisenwerks Keller")).isEqualTo("[Name] Plan, [Name]’ Ziel, im [Gym] Keller");
        // „Da“ ist zu kurz für den Genitiv: „das“ bleibt
        assertThat(run.scrub("Das Training von Da Silva")).isEqualTo("Das Training von [Name]");
    }

    @Test
    void coordinatesAreRemoved() {
        AiRun run = run(AiSubject.builder(null).build());
        assertThat(run.scrub("Ich stehe bei 52.52001, 13.40495 vor der Tür")).isEqualTo("Ich stehe bei [Ort] vor der Tür");
        assertThat(run.scrub("{\"latitude\":52.52001,\"longitude\":-13.4,\"lat\":\"52.5\"} lon=13.40495")).isEqualTo(
            "{\"latitude\":\"[Ort]\",\"longitude\":\"[Ort]\",\"lat\":\"[Ort]\"} lon=[Ort]"
        );
        assertThat(run.scrub("3 × 12.5 kg, 2.5, 5.0 kg, Pace 5.30")).isEqualTo("3 × 12.5 kg, 2.5, 5.0 kg, Pace 5.30");
    }

    @Test
    void twoDigitYearsBelongToTheLastHundredYears() {
        AiRun run = canary();
        assertThat(run.scrub("am 24.11.26")).isEqualTo("am vor 3 Tagen");
        assertThat(run.scrub("am 27.11.96")).isEqualTo("am vor etwa 30 Jahren");
    }

    @Test
    void datesBecomeRelative() {
        AiRun run = canary();
        assertThat(run.scrub("am 2026-11-24, am 26.11.2026, am 27.11., am 2026-11-26T23:30:00Z und am 1. Dezember 2026"))
            .isEqualTo("am vor 3 Tagen, am gestern, am heute, am gestern und am in 4 Tagen");
        // Zeitpunkte zählen am Tag der Person (ohne gemeldete Zone UTC)
        AiRun berlin = run(new AiSubject(null, "de", java.time.ZoneId.of("Europe/Berlin"), false, java.util.Map.of(), java.util.Set.of()));
        assertThat(berlin.scrub("am 2026-11-26T23:30:00Z")).isEqualTo("am heute");
        assertThat(run.scrub("November 3, 2026")).isEqualTo("vor 24 Tagen");
        assertThat(run.scrub("geboren 1991")).isEqualTo("geboren 35–44");
        assertThat(run.relativeDate(LocalDate.of(2025, 11, 27))).isEqualTo("vor etwa 12 Monaten");
        assertThat(run.relativeDate(LocalDate.of(2020, 1, 1))).isEqualTo("vor etwa 7 Jahren");
        assertThat(run.week(LocalDate.of(2026, 11, 12))).isEqualTo("Woche −2");
        assertThat(run.week(LocalDate.of(2026, 11, 23))).isEqualTo("diese Woche");
        // Ungültige Daten (z. B. Versionsnummern) bleiben, wie sie sind
        assertThat(run.scrub("Spring AI 2.0.3")).isEqualTo("Spring AI 2.0.3");
    }

    @Test
    void coarsening() {
        AiRun run = canary();
        assertThat(run.ageGroup(1987)).isEqualTo("35–44");
        assertThat(run.ageGroup(2010)).isEqualTo("unter 18");
        assertThat(run.ageGroup(1950)).isEqualTo("65+");
        assertThat(run.bodyWeightKg(new BigDecimal("82.6"))).isEqualTo(83);
    }

    @Test
    void healthDataOnlyWithConsentAndOnlyAsCategory() {
        assertThat(canary().health(EnumSet.of(HealthRestriction.SHOULDER))).isEmpty();
        AiRun consented = run(AiSubject.builder(null).healthConsent(true).build());
        assertThat(consented.health(EnumSet.of(HealthRestriction.KNEE, HealthRestriction.SHOULDER))).containsExactly("Schulter eingeschränkt", "Knie eingeschränkt");
        AiRun english = run(AiSubject.builder(null).healthConsent(true).language("en").build());
        assertThat(english.health(List.of(HealthRestriction.LOWER_BACK))).containsExactly("lower back restricted");
    }

    @Test
    void placeholdersAreStablePerRunAndResolveOnlyWithinIt() {
        AiRun run = canary();
        UUID plan = UUID.randomUUID();
        UUID exercise = UUID.randomUUID();
        assertThat(run.ref(ReferenceKind.PLAN, plan)).isEqualTo("P1");
        assertThat(run.ref(ReferenceKind.EXERCISE, exercise, "Mein Rudern")).isEqualTo("U1");
        assertThat(run.ref(ReferenceKind.PLAN, plan)).isEqualTo("P1");
        assertThat(run.ref(ReferenceKind.PLAN, UUID.randomUUID())).isEqualTo("P2");

        assertThat(run.resolve(ReferenceKind.PLAN, "P1")).contains(plan);
        assertThat(run.resolve(ReferenceKind.EXERCISE, "P1")).isEmpty();
        assertThat(run.resolve(ReferenceKind.PLAN, "P9")).isEmpty();
        assertThat(canary().resolve(ReferenceKind.PLAN, "P1")).as("anderer Lauf").isEmpty();

        // Bekannte IDs werden beim Senden zu ihrem Platzhalter, unbekannte zu [ID]
        assertThat(run.scrub("Plan " + plan + ", Konto " + UUID.randomUUID())).isEqualTo("Plan P1, Konto [ID]");
        assertThat(run.restoreText("Heute U1 statt P1")).isEqualTo("Heute Mein Rudern statt P1");
    }

    record ModelOutput(String plan, List<String> exercises, int sets) {}

    record RealOutput(UUID plan, List<UUID> exercises, int sets) {}

    @Test
    void structuredOutputsAreRestoredAndUnknownReferencesRejected() {
        AiRun run = canary();
        UUID plan = UUID.randomUUID();
        UUID exercise = UUID.randomUUID();
        run.ref(ReferenceKind.PLAN, plan);
        run.ref(ReferenceKind.EXERCISE, exercise);

        assertThat(run.restore(new ModelOutput("P1", List.of("U1"), 3), RealOutput.class)).isEqualTo(new RealOutput(plan, List.of(exercise), 3));
        assertThatThrownBy(() -> run.restore(new ModelOutput("P7", List.of(), 3), RealOutput.class)).isInstanceOf(UnknownReferenceException.class);
        assertThatThrownBy(() -> run.restore(new ModelOutput(UUID.randomUUID().toString(), List.of(), 3), RealOutput.class)).isInstanceOf(UnknownReferenceException.class);
    }

    @Test
    void rivalTextsBlockTheRequest() {
        AiRun run = run(AiSubject.builder(UUID.randomUUID()).exclude("Das hole ich mir zurück!").build());
        assertThatThrownBy(() -> run.scrub("Sam schrieb: das hole ich mir zurück! Was meinst du?")).isInstanceOf(ExcludedContentException.class);
        assertThat(run.scrub("Kniebeuge 5 × 5")).isEqualTo("Kniebeuge 5 × 5");
    }

    @Test
    void aClosedRunForgetsEverything() {
        AiRun run = canary();
        UUID plan = UUID.randomUUID();
        run.ref(ReferenceKind.PLAN, plan);
        run.close();
        assertThat(run.resolve(ReferenceKind.PLAN, "P1")).isEmpty();
        assertThatThrownBy(() -> run.scrub("x")).isInstanceOf(IllegalStateException.class);
    }

    @Test
    void maskedPlacesAreCountedOncePerText() {
        AiRun run = canary();
        run.scrub("Mail an a@b.example und c@d.example");
        run.scrub("Mail an a@b.example und c@d.example");
        assertThat(run.drainMasked()).containsEntry(MaskKind.EMAIL, 2);
        assertThat(run.drainMasked()).isEmpty();
    }
}

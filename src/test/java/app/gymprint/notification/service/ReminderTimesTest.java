package app.gymprint.notification.service;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;
import org.junit.jupiter.api.Test;

/** Nächster Erinnerungszeitpunkt (#92): Wochentage, Zeitzone und die Tage der Zeitumstellung. */
class ReminderTimesTest {

    private static final ZoneId BERLIN = ZoneId.of("Europe/Berlin");
    private static final int ALL_DAYS = 0b1111111;
    private static final int SUNDAY = 1 << 6;
    private static final LocalTime SIX_PM = LocalTime.of(18, 0);

    @Test
    void sixPmInBerlinIsFivePmUtcInWinterAndFourPmUtcInSummer() {
        assertThat(ReminderTimes.next(SIX_PM, ALL_DAYS, BERLIN, Instant.parse("2027-01-12T08:00:00Z"))).isEqualTo("2027-01-12T17:00:00Z");
        assertThat(ReminderTimes.next(SIX_PM, ALL_DAYS, BERLIN, Instant.parse("2027-07-13T08:00:00Z"))).isEqualTo("2027-07-13T16:00:00Z");
    }

    @Test
    void theNextTimeIsStrictlyLaterAndFollowsTheWeekdays() {
        // Dienstag 12.01.2027, 17:00 UTC ist genau die Erinnerung: die nächste kommt erst am nächsten gewählten Tag
        int mondayAndFriday = 0b0010001;
        assertThat(ReminderTimes.next(SIX_PM, mondayAndFriday, BERLIN, Instant.parse("2027-01-12T17:00:00Z"))).isEqualTo("2027-01-15T17:00:00Z");
        assertThat(ReminderTimes.next(SIX_PM, ALL_DAYS, BERLIN, Instant.parse("2027-01-12T17:00:00Z"))).isEqualTo("2027-01-13T17:00:00Z");
        // Nur Dienstag, heute schon vorbei: eine Woche später
        int tuesday = 0b0000010;
        assertThat(ReminderTimes.next(SIX_PM, tuesday, BERLIN, Instant.parse("2027-01-12T18:00:00Z"))).isEqualTo("2027-01-19T17:00:00Z");
        assertThat(ReminderTimes.next(SIX_PM, 0, BERLIN, Instant.parse("2027-01-12T18:00:00Z"))).isNull();
    }

    @Test
    void onTheDaysOfTheClockChangeSixPmStaysLocalTime() {
        // 28.03.2027 Umstellung auf Sommerzeit, 31.10.2027 zurück
        assertThat(ReminderTimes.next(SIX_PM, SUNDAY, BERLIN, Instant.parse("2027-03-27T12:00:00Z"))).isEqualTo("2027-03-28T16:00:00Z");
        assertThat(ReminderTimes.next(SIX_PM, SUNDAY, BERLIN, Instant.parse("2027-10-30T12:00:00Z"))).isEqualTo("2027-10-31T17:00:00Z");
    }

    @Test
    void aTimeInTheSpringGapMovesToTheNextValidTime() {
        // 02:30 gibt es am 28.03.2027 nicht: 03:30 Sommerzeit = 01:30 UTC
        assertThat(ReminderTimes.next(LocalTime.of(2, 30), SUNDAY, BERLIN, Instant.parse("2027-03-27T12:00:00Z"))).isEqualTo("2027-03-28T01:30:00Z");
    }

    @Test
    void aTimeInTheAutumnOverlapCountsOnlyOnce() {
        // 02:30 gibt es am 31.10.2027 zweimal (00:30 und 01:30 UTC): nur der erste Zeitpunkt
        Instant first = ReminderTimes.next(LocalTime.of(2, 30), SUNDAY, BERLIN, Instant.parse("2027-10-30T12:00:00Z"));
        assertThat(first).isEqualTo("2027-10-31T00:30:00Z");
        assertThat(ReminderTimes.next(LocalTime.of(2, 30), SUNDAY, BERLIN, first)).isEqualTo("2027-11-07T01:30:00Z");
    }

    @Test
    void anotherZoneUsesItsOwnLocalTime() {
        assertThat(ReminderTimes.next(SIX_PM, ALL_DAYS, ZoneId.of("America/New_York"), Instant.parse("2027-01-12T08:00:00Z"))).isEqualTo("2027-01-12T23:00:00Z");
    }
}

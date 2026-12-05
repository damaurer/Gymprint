package app.gymprint.notification.service;

import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

/**
 * Nächster Erinnerungszeitpunkt aus Ortszeit, Wochentagen und Zeitzone (#92, FA-NOTI-01, FA-NOTI-03), mit den
 * Zeitzonenregeln von {@code java.time}: Fällt die Uhrzeit bei der Umstellung auf Sommerzeit in die Lücke, gilt die
 * nächste gültige Uhrzeit (02:30 wird 03:30); bei der Rückstellung gibt es sie zweimal, dann gilt nur der erste
 * Zeitpunkt.
 */
final class ReminderTimes {

    private ReminderTimes() {}

    /**
     * Erster Zeitpunkt echt nach {@code after}.
     *
     * @param days Bitmaske, Bit 0 = Montag bis Bit 6 = Sonntag
     * @return {@code null}, wenn kein Wochentag gewählt ist
     */
    static Instant next(LocalTime time, int days, ZoneId zone, Instant after) {
        if ((days & 0x7f) == 0) {
            return null;
        }
        LocalDate start = after.atZone(zone).toLocalDate();
        // Acht Tage: Der gleiche Wochentag kann heute schon vorbei sein
        for (int offset = 0; offset <= 7; offset++) {
            LocalDate date = start.plusDays(offset);
            if ((days & (1 << (date.getDayOfWeek().getValue() - 1))) == 0) {
                continue;
            }
            // ZonedDateTime.of: Lücke → später verschoben, Überlappung → früherer Versatz
            Instant candidate = ZonedDateTime.of(date, time, zone).toInstant();
            if (candidate.isAfter(after)) {
                return candidate;
            }
        }
        return null;
    }
}

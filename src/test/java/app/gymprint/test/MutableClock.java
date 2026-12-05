package app.gymprint.test;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

/** Uhr, die ein Test vorstellen kann, z. B. um Fristen ablaufen zu lassen (#46). Startet bei der Systemzeit. */
public final class MutableClock extends Clock {

    private volatile Duration offset = Duration.ZERO;

    public void advance(Duration duration) {
        offset = offset.plus(duration);
    }

    public void reset() {
        offset = Duration.ZERO;
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        throw new UnsupportedOperationException("Nur UTC");
    }

    @Override
    public Instant instant() {
        return Instant.now().plus(offset);
    }
}

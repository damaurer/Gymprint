package app.gymprint.billing.repository;

import java.math.BigDecimal;
import java.sql.Date;
import java.time.LocalDate;
import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Referenzkurse der EZB (#255): Einheiten der Währung je Euro und Tag. */
@Repository
public class ExchangeRateStore {

    /** An Wochenenden und Feiertagen gilt der letzte Kurs davor, höchstens so viele Tage zurück. */
    static final int MAX_GAP_DAYS = 7;

    private final JdbcTemplate jdbc;

    public ExchangeRateStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void put(LocalDate date, String currency, BigDecimal rate) {
        jdbc.update(
            "insert into exchange_rate (rate_date, currency, rate) values (?, ?, ?) on conflict (rate_date, currency) do update set rate = excluded.rate",
            Date.valueOf(date),
            currency,
            rate
        );
    }

    /** Kurs am Tag oder der letzte davor (Wochenende, Feiertag); leer ohne Kurs in den sieben Tagen davor. */
    public Optional<BigDecimal> rateOn(LocalDate date, String currency) {
        return jdbc
            .query(
                "select rate from exchange_rate where currency = ? and rate_date <= ? and rate_date > ? order by rate_date desc limit 1",
                (rs, row) -> rs.getBigDecimal(1),
                currency,
                Date.valueOf(date),
                Date.valueOf(date.minusDays(MAX_GAP_DAYS))
            )
            .stream()
            .findFirst();
    }
}

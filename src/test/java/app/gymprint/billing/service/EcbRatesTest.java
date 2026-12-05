package app.gymprint.billing.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

/** Referenzkurse der EZB (#255): Format der Datei, keine DTD. */
class EcbRatesTest {

    @Test
    void readsTheRatesPerDay() throws IOException {
        String xml =
            """
            <?xml version="1.0" encoding="UTF-8"?>
            <gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
              <gesmes:subject>Reference rates</gesmes:subject>
              <Cube>
                <Cube time="2026-12-04"><Cube currency="USD" rate="1.0512"/><Cube currency="JPY" rate="158.20"/></Cube>
                <Cube time="2026-12-03"><Cube currency="USD" rate="1.0490"/></Cube>
              </Cube>
            </gesmes:Envelope>
            """;
        var rates = EcbRates.parse(xml.getBytes(StandardCharsets.UTF_8));
        assertThat(rates).containsExactly(
            new EcbRates.Rate(LocalDate.parse("2026-12-04"), "USD", new BigDecimal("1.0512")),
            new EcbRates.Rate(LocalDate.parse("2026-12-04"), "JPY", new BigDecimal("158.20")),
            new EcbRates.Rate(LocalDate.parse("2026-12-03"), "USD", new BigDecimal("1.0490"))
        );
    }

    @Test
    void refusesDocumentTypeDeclarations() {
        String xml = "<?xml version=\"1.0\"?><!DOCTYPE x [<!ENTITY e SYSTEM \"file:///etc/passwd\">]><Cube>&e;</Cube>";
        assertThatThrownBy(() -> EcbRates.parse(xml.getBytes(StandardCharsets.UTF_8))).isInstanceOf(IOException.class);
    }
}

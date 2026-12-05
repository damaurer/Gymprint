package app.gymprint.billing.service;

import app.gymprint.billing.repository.ExchangeRateStore;
import app.gymprint.net.OutboundHttp;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.springframework.stereotype.Component;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.xml.sax.SAXException;

/**
 * Referenzkurse der EZB (#255, ADR 0112): Die Kosten fallen beim Anbieter in USD an, abgerechnet wird in Euro mit dem
 * Kurs vom Verbrauchstag. Die EZB veröffentlicht werktags gegen 16 Uhr; die Liste der letzten 90 Tage
 * ({@code eurofxref-hist-90d.xml}) füllt Lücken nach Ausfällen. XML ohne DTD und externe Entitäten.
 */
@Component
class EcbRates {

    private final BillingProperties properties;
    private final ExchangeRateStore rates;
    private final HttpClient http;

    EcbRates(BillingProperties properties, ExchangeRateStore rates) {
        this.properties = properties;
        this.rates = rates;
        this.http = OutboundHttp.external().connectTimeout(properties.connectTimeout()).build();
    }

    /** Ein Kurs: Einheiten der Währung je Euro. */
    record Rate(LocalDate date, String currency, BigDecimal rate) {}

    /** Lädt die Kurse der letzten 90 Tage und speichert sie; liefert die Zahl der Kurse. */
    int refresh() throws IOException {
        HttpRequest request = HttpRequest.newBuilder(properties.ecbUrl()).timeout(properties.readTimeout()).GET().build();
        HttpResponse<byte[]> response;
        try {
            response = http.send(request, HttpResponse.BodyHandlers.ofByteArray());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException("unterbrochen", e);
        }
        if (response.statusCode() != 200) {
            throw new IOException("EZB " + response.statusCode());
        }
        List<Rate> parsed = parse(response.body());
        parsed.forEach(rate -> rates.put(rate.date(), rate.currency(), rate.rate()));
        return parsed.size();
    }

    /** Liest {@code <Cube time="…"><Cube currency="USD" rate="1.05"/>…</Cube>}. */
    static List<Rate> parse(byte[] xml) throws IOException {
        try {
            DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
            factory.setXIncludeAware(false);
            factory.setExpandEntityReferences(false);
            factory.setNamespaceAware(false);
            DocumentBuilder builder = factory.newDocumentBuilder();
            NodeList cubes = builder.parse(new ByteArrayInputStream(xml)).getElementsByTagName("Cube");
            List<Rate> result = new ArrayList<>();
            for (int i = 0; i < cubes.getLength(); i++) {
                Element day = (Element) cubes.item(i);
                if (!day.hasAttribute("time")) {
                    continue;
                }
                LocalDate date = LocalDate.parse(day.getAttribute("time"));
                NodeList children = day.getElementsByTagName("Cube");
                for (int j = 0; j < children.getLength(); j++) {
                    Element entry = (Element) children.item(j);
                    if (entry.hasAttribute("currency") && entry.hasAttribute("rate")) {
                        result.add(new Rate(date, entry.getAttribute("currency"), new BigDecimal(entry.getAttribute("rate"))));
                    }
                }
            }
            return result;
        } catch (ParserConfigurationException | SAXException | RuntimeException e) {
            throw new IOException("EZB-Kurse nicht lesbar", e);
        }
    }
}

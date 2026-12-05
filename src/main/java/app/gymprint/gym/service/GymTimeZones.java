package app.gymprint.gym.service;

import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Zeitzone eines neuen Gyms aus Koordinaten bzw. Land (#80). Ohne Grenzdaten der Zeitzonen: je Land eine oder mehrere
 * Zeitzonen mit einem Bezugspunkt; bei mehreren gewinnt die mit dem nächsten Bezugspunkt, ohne Koordinaten die erste
 * (Hauptstadt). Länder ohne Eintrag nehmen die Zeitzone des Geräts, wenn sie gültig ist, sonst UTC. Die Zeitzone des
 * Gyms dient nur Anzeigen wie Öffnungszeiten; Tagesgrenzen der Person kommen aus ihrem Profil.
 */
final class GymTimeZones {

    private record Zone(String id, double latitude, double longitude) {}

    /** Land (ISO 3166-1 alpha-2) → Zeitzonen mit Bezugspunkt; erste = Standard. */
    private static final Map<String, List<Zone>> ZONES = new HashMap<>();

    static {
        // Ein Land, eine Zeitzone (Bezugspunkt egal)
        String single = """
            AD Europe/Andorra; AE Asia/Dubai; AL Europe/Tirane; AM Asia/Yerevan; AT Europe/Vienna; AZ Asia/Baku;
            BA Europe/Sarajevo; BD Asia/Dhaka; BE Europe/Brussels; BG Europe/Sofia; BH Asia/Bahrain; BY Europe/Minsk;
            CH Europe/Zurich; CN Asia/Shanghai; CO America/Bogota; CR America/Costa_Rica; CY Asia/Nicosia; CZ Europe/Prague;
            DE Europe/Berlin; DK Europe/Copenhagen; DZ Africa/Algiers; EE Europe/Tallinn; EG Africa/Cairo; FI Europe/Helsinki;
            FR Europe/Paris; GB Europe/London; GE Asia/Tbilisi; GR Europe/Athens; HK Asia/Hong_Kong; HR Europe/Zagreb;
            HU Europe/Budapest; IE Europe/Dublin; IL Asia/Jerusalem; IN Asia/Kolkata; IQ Asia/Baghdad; IR Asia/Tehran;
            IS Atlantic/Reykjavik; IT Europe/Rome; JO Asia/Amman; JP Asia/Tokyo; KE Africa/Nairobi; KR Asia/Seoul;
            KW Asia/Kuwait; LB Asia/Beirut; LI Europe/Vaduz; LT Europe/Vilnius; LU Europe/Luxembourg; LV Europe/Riga;
            MA Africa/Casablanca; MC Europe/Monaco; MD Europe/Chisinau; ME Europe/Podgorica; MK Europe/Skopje; MT Europe/Malta;
            MY Asia/Kuala_Lumpur; NG Africa/Lagos; NL Europe/Amsterdam; NO Europe/Oslo; NZ Pacific/Auckland; PE America/Lima;
            PH Asia/Manila; PK Asia/Karachi; PL Europe/Warsaw; QA Asia/Qatar; RO Europe/Bucharest; RS Europe/Belgrade;
            SA Asia/Riyadh; SE Europe/Stockholm; SG Asia/Singapore; SI Europe/Ljubljana; SK Europe/Bratislava;
            SM Europe/San_Marino; TH Asia/Bangkok; TN Africa/Tunis; TR Europe/Istanbul; TW Asia/Taipei; UA Europe/Kyiv;
            UY America/Montevideo; VA Europe/Vatican; VN Asia/Ho_Chi_Minh; XK Europe/Belgrade; ZA Africa/Johannesburg;
            AR America/Argentina/Buenos_Aires""";
        for (String entry : single.split(";")) {
            String[] parts = entry.strip().split(" ");
            ZONES.put(parts[0], List.of(new Zone(parts[1], 0, 0)));
        }
        // Länder mit mehreren Zeitzonen: Bezugspunkte grob je Zone
        multi("ES", "Europe/Madrid 40.4 -3.7", "Atlantic/Canary 28.3 -15.8");
        multi("PT", "Europe/Lisbon 38.7 -9.1", "Atlantic/Madeira 32.7 -16.9", "Atlantic/Azores 37.7 -25.7");
        multi(
            "US",
            "America/New_York 40.7 -74.0",
            "America/Chicago 41.9 -87.6",
            "America/Denver 39.7 -105.0",
            "America/Phoenix 33.4 -112.1",
            "America/Los_Angeles 34.1 -118.2",
            "America/Anchorage 61.2 -149.9",
            "Pacific/Honolulu 21.3 -157.9"
        );
        multi(
            "CA",
            "America/Toronto 43.7 -79.4",
            "America/Halifax 44.6 -63.6",
            "America/St_Johns 47.6 -52.7",
            "America/Winnipeg 49.9 -97.1",
            "America/Regina 50.4 -104.6",
            "America/Edmonton 53.5 -113.5",
            "America/Vancouver 49.3 -123.1"
        );
        multi(
            "AU",
            "Australia/Sydney -33.9 151.2",
            "Australia/Brisbane -27.5 153.0",
            "Australia/Adelaide -34.9 138.6",
            "Australia/Darwin -12.5 130.8",
            "Australia/Perth -31.95 115.9",
            "Australia/Hobart -42.9 147.3"
        );
        multi("BR", "America/Sao_Paulo -23.5 -46.6", "America/Manaus -3.1 -60.0", "America/Rio_Branco -9.97 -67.8", "America/Noronha -3.85 -32.4");
        multi("MX", "America/Mexico_City 19.4 -99.1", "America/Cancun 21.2 -86.8", "America/Hermosillo 29.1 -111.0", "America/Tijuana 32.5 -117.0");
        multi(
            "RU",
            "Europe/Moscow 55.8 37.6",
            "Europe/Kaliningrad 54.7 20.5",
            "Europe/Samara 53.2 50.1",
            "Asia/Yekaterinburg 56.8 60.6",
            "Asia/Omsk 55.0 73.4",
            "Asia/Novosibirsk 55.0 82.9",
            "Asia/Krasnoyarsk 56.0 92.9",
            "Asia/Irkutsk 52.3 104.3",
            "Asia/Yakutsk 62.0 129.7",
            "Asia/Vladivostok 43.1 131.9",
            "Asia/Magadan 59.6 150.8",
            "Asia/Kamchatka 53.0 158.6"
        );
        multi("ID", "Asia/Jakarta -6.2 106.8", "Asia/Makassar -5.1 119.4", "Asia/Jayapura -2.5 140.7");
        multi("KZ", "Asia/Almaty 43.2 76.9", "Asia/Aqtobe 50.3 57.2");
        multi("CL", "America/Santiago -33.4 -70.7", "Pacific/Easter -27.1 -109.4");
        multi("EC", "America/Guayaquil -2.2 -79.9", "Pacific/Galapagos -0.9 -89.6");
    }

    private GymTimeZones() {}

    private static void multi(String country, String... zones) {
        ZONES.put(
            country,
            java.util.Arrays.stream(zones)
                .map(zone -> zone.split(" "))
                .map(parts -> new Zone(parts[0], Double.parseDouble(parts[1]), Double.parseDouble(parts[2])))
                .toList()
        );
    }

    /**
     * @param country ISO-Code, groß
     * @param latitude Breite des Gyms oder leer
     * @param longitude Länge des Gyms oder leer
     * @param deviceZone Zeitzone des Geräts (nur für Länder ohne Eintrag) oder leer
     */
    static String of(String country, Double latitude, Double longitude, String deviceZone) {
        List<Zone> zones = ZONES.get(country.toUpperCase(Locale.ROOT));
        if (zones == null) {
            return valid(deviceZone) ? deviceZone : "UTC";
        }
        if (zones.size() == 1 || latitude == null || longitude == null) {
            return zones.getFirst().id();
        }
        Zone nearest = zones.getFirst();
        double best = Double.MAX_VALUE;
        for (Zone zone : zones) {
            double distance = distance(latitude, longitude, zone.latitude(), zone.longitude());
            if (distance < best) {
                best = distance;
                nearest = zone;
            }
        }
        return nearest.id();
    }

    static boolean valid(String zone) {
        if (zone == null || zone.isBlank() || zone.length() > 64) {
            return false;
        }
        try {
            return ZoneId.getAvailableZoneIds().contains(ZoneId.of(zone).getId());
        } catch (DateTimeException e) {
            return false;
        }
    }

    /** Winkelabstand auf der Kugel; für den Vergleich reicht er ohne Radius. */
    private static double distance(double lat1, double lon1, double lat2, double lon2) {
        double dLat = Math.toRadians(lat2 - lat1);
        double dLon = Math.toRadians(lon2 - lon1);
        double a = Math.pow(Math.sin(dLat / 2), 2) + Math.cos(Math.toRadians(lat1)) * Math.cos(Math.toRadians(lat2)) * Math.pow(Math.sin(dLon / 2), 2);
        return 2 * Math.asin(Math.sqrt(a));
    }
}

package app.gymprint.gym.service;

import app.gymprint.net.OutboundHttp;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Anfragen an den selbst betriebenen Photon-Dienst (#81, docs/02 §3.7.11). Absichtlich der {@link HttpClient} des JDK
 * statt eines Spring-Clients: Dessen Debug-Protokoll schriebe die Adresse mit Suchtext und Koordinaten. Fehler werden
 * zu {@link GeoUnavailableException} ohne Meldung und ohne Ursache, damit nichts davon in ein Log gelangt.
 *
 * <p>Ohne Proxy: Photon steht im internen Netz neben Gymprint.
 */
public class PhotonClient {

    /** Stand des Index aus {@code /status}. */
    public record Status(Instant importDate, String version) {}

    private final URI base;
    private final Duration timeout;
    private final JsonMapper json;
    private final HttpClient http;

    public PhotonClient(URI base, Duration timeout, JsonMapper json) {
        this.base = URI.create(base.toString().endsWith("/") ? base.toString() : base + "/");
        this.timeout = timeout;
        this.json = json;
        this.http = OutboundHttp.internal().connectTimeout(timeout).followRedirects(HttpClient.Redirect.NEVER).build();
    }

    /**
     * Vorwärtssuche ({@code /api}).
     *
     * @param latitude Ortsbezug für die Sortierung nach Nähe, sonst leer
     * @param bbox Begrenzung {@code minLon,minLat,maxLon,maxLat}
     */
    public List<GeoAddress> search(String text, Double latitude, Double longitude, String language, String bbox, int limit) {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("q", text);
        params.put("limit", Integer.toString(limit));
        params.put("lang", language);
        params.put("bbox", bbox);
        if (latitude != null && longitude != null) {
            params.put("lat", coordinate(latitude));
            params.put("lon", coordinate(longitude));
        }
        return features(get("api", params));
    }

    /** Rückwärtssuche ({@code /reverse}): nächste Adresse im Umkreis von {@code radiusKm}. */
    public List<GeoAddress> reverse(double latitude, double longitude, String language, double radiusKm, int limit) {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("lat", coordinate(latitude));
        params.put("lon", coordinate(longitude));
        params.put("lang", language);
        params.put("radius", Double.toString(radiusKm));
        params.put("limit", Integer.toString(limit));
        return features(get("reverse", params));
    }

    /** Erreichbarkeit und Stand des Index ({@code /status}). */
    public Status status() {
        JsonNode body = get("status", Map.of());
        if (!"Ok".equalsIgnoreCase(body.path("status").asString(""))) {
            throw new GeoUnavailableException("status");
        }
        Instant importDate = null;
        String date = body.path("import_date").asString(null);
        if (date != null) {
            try {
                importDate = Instant.parse(date);
            } catch (DateTimeParseException e) {
                importDate = null;
            }
        }
        return new Status(importDate, body.path("version").asString(null));
    }

    private JsonNode get(String path, Map<String, String> params) {
        String query = params
            .entrySet()
            .stream()
            .map(entry -> entry.getKey() + "=" + URLEncoder.encode(entry.getValue(), StandardCharsets.UTF_8))
            .collect(Collectors.joining("&"));
        URI uri = base.resolve(query.isEmpty() ? path : path + "?" + query);
        HttpRequest request = HttpRequest.newBuilder(uri).timeout(timeout).header("Accept", "application/json").GET().build();
        HttpResponse<byte[]> response;
        try {
            response = http.send(request, HttpResponse.BodyHandlers.ofByteArray());
        } catch (HttpTimeoutException e) {
            throw new GeoUnavailableException("timeout");
        } catch (IOException e) {
            throw new GeoUnavailableException("io");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new GeoUnavailableException("io");
        }
        if (response.statusCode() != 200) {
            throw new GeoUnavailableException("status");
        }
        JsonNode body;
        try {
            body = json.readTree(response.body());
        } catch (JacksonException e) {
            throw new GeoUnavailableException("response");
        }
        if (body == null || !body.isObject()) {
            throw new GeoUnavailableException("response");
        }
        return body;
    }

    private static List<GeoAddress> features(JsonNode body) {
        JsonNode features = body.path("features");
        if (!features.isArray()) {
            throw new GeoUnavailableException("response");
        }
        List<GeoAddress> result = new ArrayList<>();
        for (JsonNode feature : features) {
            GeoAddress address = address(feature);
            if (address != null) {
                result.add(address);
            }
        }
        return result;
    }

    /** Ein GeoJSON-Feature von Photon; ohne Punktkoordinaten {@code null}. */
    static GeoAddress address(JsonNode feature) {
        JsonNode coordinates = feature.path("geometry").path("coordinates");
        if (!coordinates.isArray() || coordinates.size() < 2 || !coordinates.get(0).isNumber() || !coordinates.get(1).isNumber()) {
            return null;
        }
        JsonNode properties = feature.path("properties");
        String type = text(properties, "type");
        String name = text(properties, "name");
        String street = text(properties, "street");
        String houseNumber = text(properties, "housenumber");
        String city = text(properties, "city");
        boolean place = type != null && List.of("city", "locality", "district").contains(type);
        if (city == null && place) {
            city = name;
        }
        if (street == null && "street".equals(type)) {
            street = name;
        }
        // Benannt ist ein Treffer nur, wenn der Name weder Straße noch Ort ist (z. B. ein Studio)
        String poiName = name != null && !name.equals(street) && !name.equals(city) && !place ? name : null;
        String postalCode = text(properties, "postcode");
        String country = text(properties, "countrycode");
        country = country == null ? null : country.toUpperCase(Locale.ROOT);
        return new GeoAddress(
            label(poiName, street, houseNumber, postalCode, city, text(properties, "country")),
            poiName,
            street,
            houseNumber,
            postalCode,
            city,
            country,
            coordinates.get(1).asDouble(),
            coordinates.get(0).asDouble(),
            type
        );
    }

    /** Anzeigetext wie „Studio, Straße 1, 50667 Köln, Deutschland“. */
    static String label(String name, String street, String houseNumber, String postalCode, String city, String country) {
        List<String> parts = new ArrayList<>();
        if (name != null) {
            parts.add(name);
        }
        if (street != null) {
            parts.add(houseNumber == null ? street : street + " " + houseNumber);
        }
        String place = postalCode == null ? city : city == null ? postalCode : postalCode + " " + city;
        if (place != null) {
            parts.add(place);
        }
        if (country != null) {
            parts.add(country);
        }
        return String.join(", ", parts);
    }

    private static String text(JsonNode node, String field) {
        JsonNode value = node.get(field);
        if (value == null || !value.isString()) {
            return null;
        }
        String text = value.asString().strip();
        return text.isEmpty() ? null : text;
    }

    private static String coordinate(double value) {
        return String.format(Locale.ROOT, "%.6f", value);
    }
}

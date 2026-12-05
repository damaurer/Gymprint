package app.gymprint.gym.service;

/**
 * Adressvorschlag oder Ergebnis der Rückwärtssuche (#81): schlanke Abbildung eines Photon-Treffers. Felder ohne Wert
 * bleiben leer; {@code label} ist der Anzeigetext in der Sprache der Anfrage.
 *
 * @param name Name des Orts, falls es ein benannter Ort ist (z. B. ein Studio), sonst leer
 * @param country Land als ISO-3166-Code (groß), z. B. {@code DE}
 * @param type Art des Treffers aus Photon ({@code house}, {@code street}, {@code city} …)
 */
public record GeoAddress(
    String label,
    String name,
    String street,
    String houseNumber,
    String postalCode,
    String city,
    String country,
    double latitude,
    double longitude,
    String type
) {
    /** Straße und Hausnummer, wie sie im Gym unter {@code address} stehen. */
    public String streetAddress() {
        if (street == null) {
            return null;
        }
        return houseNumber == null ? street : street + " " + houseNumber;
    }
}

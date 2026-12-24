package app.gymprint.mobile;

import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Kennungen der Apps für Android und iOS (native Apps). Leere Werte schalten die jeweilige
 * Datei unter {@code /.well-known/} ab (404), damit eine Umgebung ohne veröffentlichte App keine fremde App bestätigt.
 *
 * @param android Android-App
 * @param ios iOS-App
 */
@ConfigurationProperties(prefix = "gymprint.mobile")
public record MobileAppProperties(Android android, Ios ios) {

    public MobileAppProperties {
        android = android == null ? new Android(null, null) : android;
        ios = ios == null ? new Ios(null) : ios;
    }

    /**
     * @param packageName Paketname der App, z. B. {@code app.gymprint}
     * @param certFingerprints SHA-256-Fingerabdrücke der Signaturschlüssel (Upload-Schlüssel und Schlüssel der
     *     Play-App-Signatur), Hex mit Doppelpunkten
     */
    public record Android(String packageName, List<String> certFingerprints) {
        public Android {
            certFingerprints = certFingerprints == null ? List.of() : certFingerprints.stream().map(String::strip).filter(value -> !value.isEmpty()).toList();
        }

        public boolean configured() {
            return packageName != null && !packageName.isBlank() && !certFingerprints.isEmpty();
        }
    }

    /**
     * @param appIds App-IDs aus Team-ID und Bundle-ID, z. B. {@code ABCDE12345.app.gymprint}
     */
    public record Ios(List<String> appIds) {
        public Ios {
            appIds = appIds == null ? List.of() : appIds.stream().map(String::strip).filter(value -> !value.isEmpty()).toList();
        }

        public boolean configured() {
            return !appIds.isEmpty();
        }
    }
}

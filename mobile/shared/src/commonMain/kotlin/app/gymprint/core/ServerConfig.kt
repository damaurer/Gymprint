package app.gymprint.core

/** Bau-Variante der App. [key] steht in den Build-Dateien von Android und iOS. */
public enum class AppEnvironment(public val key: String) {
    LOCAL("local"),
    STAGING("staging"),
    PRODUCTION("production"),
}

/**
 * Server, mit dem die App spricht. Unverschlüsselt nur in der lokalen Variante, sonst immer https.
 */
public class ServerConfig private constructor(
    public val environment: AppEnvironment,
    public val host: String,
) {
    public val baseUrl: String =
        (if (environment == AppEnvironment.LOCAL) "http://" else "https://") + host

    public companion object {
        // Rechnername oder IPv4 mit optionalem Port; kein Schema, kein Pfad, keine Zugangsdaten
        private val HOST = Regex("[a-z0-9]([a-z0-9.-]*[a-z0-9])?(:[0-9]{1,5})?")

        /** Baut die Angaben aus den Werten der Build-Dateien; falsche Werte beenden den Start sofort. */
        public fun of(environmentKey: String, host: String): ServerConfig {
            val environment = AppEnvironment.entries.find { it.key == environmentKey }
            requireNotNull(environment) { "Unbekannte Bau-Variante: $environmentKey" }
            require(HOST.matches(host)) { "Ungültige Serveradresse: $host" }
            return ServerConfig(environment, host)
        }
    }
}

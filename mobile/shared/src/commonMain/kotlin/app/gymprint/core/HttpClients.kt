package app.gymprint.core

import io.ktor.client.HttpClient
import io.ktor.client.HttpClientConfig
import io.ktor.client.engine.HttpClientEngine
import io.ktor.client.plugins.HttpTimeout
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.plugins.defaultRequest
import io.ktor.serialization.kotlinx.json.json
import kotlinx.serialization.json.Json

/** Unbekannte Felder sind erlaubt: Der Server darf vor den Apps erweitert werden. */
internal val GymprintJson: Json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
}

/** HTTP-Technik des Systems: OkHttp auf Android, NSURLSession auf iOS. */
internal expect fun platformEngine(): HttpClientEngine

/** Der einzige Weg zu einem HTTP-Client; Anmeldung und Fehlerbehandlung ergänzt #3447. */
internal fun gymprintHttpClient(
    server: ServerConfig,
    engine: HttpClientEngine = platformEngine(),
): HttpClient = HttpClient(engine) { gymprintDefaults(server) }

private fun HttpClientConfig<*>.gymprintDefaults(server: ServerConfig) {
    expectSuccess = false
    install(ContentNegotiation) { json(GymprintJson) }
    install(HttpTimeout) {
        connectTimeoutMillis = 10_000
        requestTimeoutMillis = 30_000
    }
    defaultRequest { url(server.baseUrl) }
}

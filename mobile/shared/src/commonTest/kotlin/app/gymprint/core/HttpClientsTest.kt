package app.gymprint.core

import io.ktor.client.call.body
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respond
import io.ktor.client.request.get
import io.ktor.http.HttpHeaders
import io.ktor.http.headersOf
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.Serializable
import kotlin.test.Test
import kotlin.test.assertEquals

class HttpClientsTest {
    @Serializable
    private data class Answer(val name: String, val note: String? = null)

    @Test
    fun callsTheConfiguredServerAndIgnoresUnknownFields() = runTest {
        val engine = MockEngine {
            respond("""{"name":"Gymprint","new":1}""", headers = headersOf(HttpHeaders.ContentType, "application/json"))
        }
        val client = gymprintHttpClient(ServerConfig.of("staging", "staging.example.org"), engine)

        assertEquals(Answer("Gymprint"), client.get("/api/public/test").body())
        assertEquals("https://staging.example.org/api/public/test", engine.requestHistory.single().url.toString())
    }
}

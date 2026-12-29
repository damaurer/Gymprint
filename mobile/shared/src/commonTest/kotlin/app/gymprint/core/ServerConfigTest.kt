package app.gymprint.core

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class ServerConfigTest {
    @Test
    fun probe() { kotlin.test.assertEquals(1, 2) }

    @Test
    fun onlyTheLocalVariantIsUnencrypted() {
        assertEquals("http://localhost:8080", ServerConfig.of("local", "localhost:8080").baseUrl)
        assertEquals("https://staging.example.org", ServerConfig.of("staging", "staging.example.org").baseUrl)
        assertEquals("https://example.org", ServerConfig.of("production", "example.org").baseUrl)
    }

    @Test
    fun rejectsUnknownVariants() {
        assertFailsWith<IllegalArgumentException> { ServerConfig.of("Production", "example.org") }
    }

    @Test
    fun rejectsAnythingButAHost() {
        listOf("", "https://example.org", "example.org/api", "user@example.org", "example.org:", "-example.org").forEach {
            assertFailsWith<IllegalArgumentException>(it) { ServerConfig.of("production", it) }
        }
    }
}

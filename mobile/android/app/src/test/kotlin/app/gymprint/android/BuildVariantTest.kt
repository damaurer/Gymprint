package app.gymprint.android

import app.gymprint.core.ServerConfig
import org.junit.Assert.assertEquals
import org.junit.Test

/** Läuft je Variante: Kennung und Adresse aus der Build-Datei sind für den Kern gültig. */
class BuildVariantTest {
    @Test
    fun theCoreAcceptsTheVariant() {
        val server = ServerConfig.of(BuildConfig.FLAVOR, BuildConfig.SERVER_HOST)

        assertEquals(BuildConfig.FLAVOR, server.environment.key)
        val suffix = if (BuildConfig.FLAVOR == "production") "" else ".${BuildConfig.FLAVOR}"
        assertEquals("app.gymprint$suffix", BuildConfig.APPLICATION_ID)
    }
}

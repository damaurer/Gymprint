package app.gymprint.core

import app.cash.sqldelight.db.SqlDriver
import app.gymprint.core.db.GymprintDatabase
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** Leere Datenbank mit Schema im Arbeitsspeicher. */
internal expect fun inMemoryDriver(): SqlDriver

class DatabaseTest {
    @Test
    fun storesAndReplacesValues() {
        val driver = inMemoryDriver()
        val meta = GymprintDatabase(driver).metaQueries

        assertNull(meta.valueOf("epoch").executeAsOneOrNull())
        meta.put("epoch", "1")
        meta.put("epoch", "2")
        assertEquals("2", meta.valueOf("epoch").executeAsOne())
        driver.close()
    }
}

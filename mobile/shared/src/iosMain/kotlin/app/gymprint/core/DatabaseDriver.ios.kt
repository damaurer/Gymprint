package app.gymprint.core

import app.cash.sqldelight.db.SqlDriver
import app.cash.sqldelight.driver.native.NativeSqliteDriver
import app.gymprint.core.db.GymprintDatabase

/** Lokale Datenbank [name] im Speicher der App. */
internal fun databaseDriver(name: String): SqlDriver =
    NativeSqliteDriver(GymprintDatabase.Schema, name)

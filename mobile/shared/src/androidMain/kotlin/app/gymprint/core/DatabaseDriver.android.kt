package app.gymprint.core

import android.content.Context
import app.cash.sqldelight.db.SqlDriver
import app.cash.sqldelight.driver.android.AndroidSqliteDriver
import app.gymprint.core.db.GymprintDatabase

/** Lokale Datenbank [name] im Speicher der App. */
internal fun databaseDriver(context: Context, name: String): SqlDriver =
    AndroidSqliteDriver(GymprintDatabase.Schema, context, name)

package app.gymprint.core

import app.cash.sqldelight.db.SqlDriver
import app.cash.sqldelight.driver.native.inMemoryDriver
import app.gymprint.core.db.GymprintDatabase

internal actual fun inMemoryDriver(): SqlDriver = inMemoryDriver(GymprintDatabase.Schema)

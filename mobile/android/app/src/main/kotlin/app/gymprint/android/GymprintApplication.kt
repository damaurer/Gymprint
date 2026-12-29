package app.gymprint.android

import android.app.Application
import app.gymprint.core.ServerConfig

class GymprintApplication : Application() {
    val server: ServerConfig by lazy { ServerConfig.of(BuildConfig.FLAVOR, BuildConfig.SERVER_HOST) }
}

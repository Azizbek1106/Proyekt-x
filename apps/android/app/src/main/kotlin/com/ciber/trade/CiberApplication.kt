package com.ciber.trade

import android.app.Application

class CiberApplication : Application() {
    val container: AppContainer by lazy { AppContainer(this) }
}

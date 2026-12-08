package chat.medusa.messenger

import android.app.Application
import chat.medusa.messenger.core.MedusaRepository
import chat.medusa.messenger.security.AppLock

class MedusaApp : Application() {
    val repository: MedusaRepository by lazy { MedusaRepository(this) }
    val appLock: AppLock by lazy { AppLock(this) }
}

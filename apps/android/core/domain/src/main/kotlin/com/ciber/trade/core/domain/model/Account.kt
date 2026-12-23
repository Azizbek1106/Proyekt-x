package com.ciber.trade.core.domain.model

import java.time.Instant

enum class Role { OWNER, TRADER, VIEWER }

enum class AccessStatus { PENDING, APPROVED, DECLINED, REVOKED }

data class User(
    val id: String,
    val name: String,
    val email: String,
    val role: Role,
    val access: AccessStatus,
    val secondFactorEnabled: Boolean,
)

/** Who is signed in. Tokens are not here on purpose: they belong to the secure store, not to screens or logs. */
data class UserSession(
    val user: User,
    val expiresAt: Instant,
) {
    fun isActive(now: Instant): Boolean = now < expiresAt && user.access == AccessStatus.APPROVED
}

data class AuditEvent(
    val id: String,
    val time: Instant,
    val actor: String,
    val action: String,
    val allowed: Boolean,
    val correlationId: String,
)

enum class ThemeChoice { SYSTEM, DARK, LIGHT }

data class AppSettings(
    val theme: ThemeChoice = ThemeChoice.SYSTEM,
    val reduceMotion: Boolean = false,
    val hideBalance: Boolean = false,
    /** Buttons say what they did, in a recorded voice. */
    val buttonVoice: Boolean = true,
    val watchlist: Watchlist = Watchlist(emptyList()),
    /** Null: the app shows its labelled sample data. */
    val server: ServerAddress? = null,
)

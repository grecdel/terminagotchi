package fr.terminagotchi

import android.os.SystemClock
import java.util.UUID

/** La bulle et le terminal vivent dans le même processus. L'Intent ne contient
 * que le ticket à usage unique, jamais le texte saisi. Un redémarrage l'annule. */
internal object BrouillonBulle {
    const val EXTRA = "fr.terminagotchi.BROUILLON"
    private data class Offre(val ticket: String, val texte: String, val depuis: Long)
    private var offre: Offre? = null

    @Synchronized fun proposer(texte: String): String {
        val ticket = UUID.randomUUID().toString()
        offre = Offre(ticket, texte, SystemClock.elapsedRealtime())
        return ticket
    }

    @Synchronized fun prendre(ticket: String): String? {
        val proposition = offre ?: return null
        if (ticket != proposition.ticket) return null
        offre = null
        if (SystemClock.elapsedRealtime() - proposition.depuis !in 0L..15_000L) return null
        return proposition.texte.trim().takeIf { it.isNotEmpty() }
    }
}

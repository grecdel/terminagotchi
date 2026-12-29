package fr.terminagotchi

import android.app.Activity
import android.content.Context

/** Canal éducatif sans superposition ni service de premier plan. */
internal object Bulle {
    fun reprendre(ctx: Context) = Unit
    fun commande(act: Activity, jeu: Jeu, reste: String): String = t("bulle.impossible")
}

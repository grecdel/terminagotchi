package fr.terminagotchi

import android.content.Context

/** Aucun récepteur ni rappel programmé sur le canal éducatif. */
internal object Rappels {
    fun programmer(ctx: Context) = Unit
}

/** Maintient les appels du terminal et du widget sans lire de préférences ni publier de notification. */
internal object NotifVie {
    const val RATIONS = 0
    val modifie = 0L
    fun voulue(ctx: Context) = false
    fun permise(ctx: Context) = false
    fun autorisees(ctx: Context) = false
    fun regler(ctx: Context, on: Boolean) = Unit
    fun rationsDuJour(jeu: Jeu) = 0
    fun maj(ctx: Context, jeu: Jeu) = Unit
}

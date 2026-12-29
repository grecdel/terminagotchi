package fr.terminagotchi

import android.app.Activity
import android.content.Context

/**
 * La mise à jour depuis l'appli N'EXISTE PAS dans cette version : F-Droid (qui met à jour lui-même et refuse les
 * applis qui se mettent à jour toutes seules), les versions d'essai, les constructions locales. Aucun code réseau
 * de mise à jour, aucune permission d'installer, aucun fournisseur de fichiers (voir app/build.gradle.kts).
 * La vraie version : app/src/maj/java/fr/terminagotchi/Maj.kt (mêmes fonctions).
 */
object Maj {
    const val DISPONIBLE = false
    fun ligneReglage(ctx: Context): String = ""
    fun reglages(act: Activity, jeu: Jeu, dire: (String) -> Unit) {}
    fun commande(act: Activity, jeu: Jeu, mot: String?, dire: (String) -> Unit): String = t("ui.maj.indisponible")
    fun auLancement(act: Activity, jeu: Jeu, dire: (String) -> Unit) {}
}

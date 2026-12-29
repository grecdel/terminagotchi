package fr.terminagotchi

/** Dernier exercice de la Citadelle. Les trois incidents vivent dans la partie. */
object VagueSimulee {
    private const val SECRET = "secrets_du_pont_levis.txt"
    private const val CHERCHE = "find . -name \"*.glitch\""
    private fun scenario() = Citadelle.donnees().getJSONObject("vague")
    private fun etat(j: Jeu) = j.module("vagueSimulee")
    private fun active(j: Jeu) = etat(j).optBoolean("lancee")

    fun glitchs(j: Jeu): List<String> {
        if (!active(j) || etat(j).optBoolean("nettoye")) return emptyList()
        val noms = scenario().getJSONArray("glitchs")
        return List(noms.length()) { noms.getString(it) }.sorted()
    }

    fun mode(j: Jeu) = if (!active(j)) null else if (etat(j).optBoolean("ferme")) "-rw-------" else "-rw-r--r--"

    fun documents(j: Jeu): Map<String,String> = buildMap {
        if (active(j)) {
            put("citadelle/$SECRET", "🌉")
            for (nom in glitchs(j)) put("citadelle/$nom", t("cit.meuble.glitch"))
        }
    }

    private fun bilan(j: Jeu) = Citadelle.tableau(glitchs(j).size,
        if (etat(j).optBoolean("calme")) 0 else 1, if (mode(j) == "-rw-------") 0 else 1)

    fun carnet(j: Jeu) = when {
        !active(j) -> ""
        etat(j).optBoolean("verifie") && bilan(j).all { it.third } -> "[vague] ${t("cit.vague.repoussee")} (repoussee)"
        else -> "[vague] lancee"
    }

    fun repondre(j: Jeu, ligne: String): Commandes.Reponse {
        val e = etat(j)
        fun tr(fr: String, en: String) = if (Langue.courante=="fr") fr else en
        fun retour(s: String, pause: Boolean = true, sauver: Boolean = false) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur=Commandes.BLEU,
                sansTour=pause, sauverSansTour=sauver)
        fun marquer(cle: String, texte: String): Commandes.Reponse {
            val nouveau = !e.optBoolean(cle)
            if (nouveau) e.put(cle,true)
            return retour(texte, sauver=nouveau)
        }
        fun aide() = retour(tr("Relis la consigne avec +.", "Review the task with +."))
        if (ligne=="ss -tln") return retour(Port.ecouteSimulee(), j.etape!=0)
        val debut = ligne=="citadelle vague" && j.etape==1 && !active(j)
        if (debut) e.put("lancee",true)
        if (!active(j) || (!debut && j.etape!=2)) return aide()
        val d = Citadelle.donnees()
        val pid = d.getInt("pid_fictif") + 7 * d.getJSONArray("processus").length()
        val voir = "citadelle ps"
        val fermer = "chmod 600 $SECRET"
        when (ligne) {
            CHERCHE -> return marquer("vus", glitchs(j).joinToString("\n") { "./$it" }.ifEmpty { "✓ *.glitch → 0" })
            "$CHERCHE -delete" -> return if (e.optBoolean("vus")) marquer("nettoye","✓ *.glitch → 0") else retour(CHERCHE)
            voir -> return if (e.optBoolean("calme")) retour(t("cit.ps.aucun"))
                else marquer("observe", "PID   ${tr("Fantôme","Ghost")}\n$pid  ${scenario().getString("processus")}")
            "kill $pid" -> return if (e.optBoolean("observe")) marquer("calme",t("cit.ps.aucun")) else retour(voir)
            fermer -> return marquer("ferme","-rw-------  $SECRET")
            "citadelle vague", "citadelle tableau" -> Unit
            else -> return aide()
        }
        val compte = bilan(j)
        val gagne = ligne=="citadelle tableau" && compte.all { it.third }
        if (gagne) e.put("verifie",true)
        return retour(buildString {
            if (ligne=="citadelle vague") {
                appendLine("🌊 "+t("cit.vague.titre"))
                appendLine(t("cit.vague.texte"))
            }
            appendLine(t("cit.tableau.titre"))
            for ((nom,n,ok) in compte) {
                val piste = when (nom) {
                    "glitchs" -> if (e.optBoolean("vus")) "$CHERCHE -delete" else CHERCHE
                    "processus" -> if (e.optBoolean("observe")) "kill $pid" else voir
                    else -> fermer
                }
                appendLine((if (ok) "✔ " else "✖ ")+t("cit.tableau.$nom")+"  "+n+if (ok) "" else " → $piste")
            }
            append(when {
                gagne -> t("cit.vague.gagne")
                compte.all { it.third } -> "citadelle tableau"
                else -> t("cit.vague.encore")
            })
        }, !debut && !gagne)
    }
}

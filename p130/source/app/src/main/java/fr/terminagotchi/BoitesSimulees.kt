package fr.terminagotchi

/** Les chemins sont des clés du décor. La partie ne conserve que les étapes accomplies. */
object BoitesSimulees {
    val lecons = mapOf("cit13" to "enumeration", "cit14" to "droits", "cit15" to "secrets")
    private const val BASE = "citadelle/boites/"
    private const val HISTORIQUE = ".historique_fictif"
    private val genres = listOf("entree", "donjon")
    private fun fait(j: Jeu, cle: String) = j.extra.optJSONObject("boitesSimulees")?.optBoolean(cle) == true
    private fun valider(j: Jeu, cle: String) { j.module("boitesSimulees").put(cle,true) }
    private fun paire(j: Jeu, id: String) = genres.all { fait(j,"$id.$it") }
    fun historiqueRetire(j: Jeu) = fait(j,"retrait")

    fun carnet(j: Jeu) = buildString {
        for (id in lecons.values) {
            for (genre in genres) if (fait(j,"$id.$genre")) appendLine("[drapeau] $id $genre (ok)")
            if (paire(j,id)) appendLine("[drapeaux] $id (ok)")
            if (id == "secrets" && fait(j,"rotation")) appendLine("[rotation] secrets (ok)")
            if (fait(j,"inspecteur.$id")) appendLine("[inspecteur] $id (ok)")
        }
    }

    private data class Entree(val mode: Int, val texte: String? = null)
    private fun contenu(j: Jeu, id: String): Map<String,Entree> {
        val b = Citadelle.boite(id) ?: return emptyMap()
        val resultat = linkedMapOf<String,Entree>()
        fun droits(nom: String, initial: Int): Int = when {
            id == "secrets" && nom == "config.ini" && fait(j,"rotation") -> "600".toInt(8)
            fait(j,"ferme.$id") && (id == "droits" || nom == ".cave_oubliee") ->
                Citadelle.chmodMode("o-rwx",initial) ?: initial
            else -> initial
        }
        val dossiers = b.getJSONObject("dossiers")
        for (nom in dossiers.keys()) resultat[nom] = Entree(droits(nom,dossiers.getString(nom).toInt(8)))
        val fichiers = b.getJSONArray("fichiers")
        for (i in 0 until fichiers.length()) {
            val f = fichiers.getJSONObject(i)
            val nom = f.getString("chemin")
            if (id == "secrets" && nom == HISTORIQUE && historiqueRetire(j)) continue
            val texte = if (id == "secrets" && nom == "config.ini" && fait(j,"rotation")) {
                t("cit.boite.config_neuf","exemple" to "🔄")
            } else {
                val jeton = if (f.has("drapeau")) Citadelle.drapeau(Histoire.graine(j),id,f.getString("drapeau")) else ""
                t(f.getString("texte"),"drapeau" to jeton)
            }
            resultat[nom] = Entree(droits(nom,f.getString("mode").toInt(8)),texte.trimEnd() + "\n")
        }
        return resultat
    }

    fun documents(j: Jeu): Map<String,String> = buildMap {
        val faits = Histoire.faits(j)
        if ("cit12" !in faits) return@buildMap
        for ((lecon,id) in lecons) {
            for ((nom,e) in contenu(j,id)) if (e.texte != null) put("$BASE$id/$nom",e.texte)
            if (lecon !in faits) break
        }
    }

    fun mode(j: Jeu, rel: String): String? {
        val chemin = rel.removePrefix(BASE)
        val e = contenu(j,chemin.substringBefore('/'))[chemin.substringAfter('/')] ?: return null
        return (if (e.texte == null) "d" else "-") + Citadelle.modeTexte(e.mode)
    }

    fun modes(j: Jeu, id: String): Map<String,Int> = contenu(j,id).mapValues { it.value.mode }

    fun repondre(j: Jeu, id: String, c: Histoire.Courante, ligne: String): Commandes.Reponse {
        fun retour(texte: String, pause: Boolean = false) =
            Commandes.Reponse("Simulation • Termina\n$texte", couleur=Commandes.BLEU, sansTour=pause)
        fun aide() = retour(if (Langue.courante=="fr") "Relis la consigne avec +." else "Review the task with +.",true)
        val modele = Commandes.modeleBoite(ligne) ?: return aide()
        val k = c.etapes.indexOfFirst { it.cmd == modele }
        val lecture = k < j.etape
        if (id == "secrets" && fait(j,"rotation") && ligne == "citadelle drapeau " +
            Citadelle.drapeau(Histoire.graine(j),id,"donjon")) return retour(t("cit.drapeau.perime"),true)
        if (k !in 0..j.etape) return aide()
        val entries = contenu(j,id)
        val prefixe = "boites/$id/"
        when {
            modele == "citadelle boites" -> return retour(Citadelle.lignesBoites(j).joinToString("\n"),lecture)
            modele.startsWith("find ") -> {
                val noms = entries.filterValues { it.mode and 2 != 0 }.keys
                return retour(noms.joinToString("\n") { prefixe + it }.ifEmpty { "∅" },lecture)
            }
            modele.startsWith("grep ") -> {
                val mot = if (id == "secrets") "mot_de_passe" else "TG{"
                val lignes = entries.flatMap { (nom,e) ->
                    e.texte.orEmpty().lines().filter { mot in it }.map { "$prefixe$nom:$it" }
                }
                return retour(lignes.joinToString("\n").ifEmpty { "∅" },lecture)
            }
            lecture -> return aide()
            modele == "citadelle drapeau ?" -> {
                if (ligne == modele) return retour(t("cit.drapeau.aide"),true)
                val jeton = ligne.substringAfterLast(' ')
                val genre = genres.firstOrNull { jeton == Citadelle.drapeau(Histoire.graine(j),id,it) }
                    ?: return retour(t("cit.drapeau.faux"),true)
                if (fait(j,"$id.$genre")) return retour(t("cit.drapeau.encore"),true)
                val boite = t("cit.boite.$id")
                val message = t("cit.drapeau.ok","boite" to boite,"genre" to t("cit.genre.$genre"))
                val second = genres.any { fait(j,"$id.$it") }
                valider(j,"$id.$genre")
                return retour("🚩 $message\n" + if (second) t("cit.drapeau.deux","boite" to boite) else t("cit.drapeau.encore"))
            }
            !paire(j,id) -> return retour(t("cit.inspecteur.enquete"),true)
            modele.startsWith("chmod ") -> {
                valider(j,"ferme.$id")
                return retour(modes(j,id).map { (nom,m) -> Citadelle.modeTexte(m)+"  "+nom }.joinToString("\n"))
            }
            modele.startsWith("rm ") -> {
                valider(j,"retrait")
                return retour("− $HISTORIQUE")
            }
            modele == "citadelle rotation secrets" && historiqueRetire(j) -> {
                valider(j,"rotation")
                return retour("🔄 " + t("cit.rotation.ok"))
            }
            modele == "citadelle inspecteur $id" -> {
                val regles = Citadelle.inspecter(Citadelle.boite(id)!!,modes(j,id),fait(j,"rotation"))
                if (regles.isEmpty() || regles.any { !it.second }) return retour(t("cit.inspecteur.encore"),true)
                valider(j,"inspecteur.$id")
                val lignes = regles.map { (r,_) -> "✔ " + t("cit.inspecteur.${r.substringBefore(':')}.ok",
                    "chemin" to r.substringAfter(':',"")) }
                return retour((lignes + t("cit.inspecteur.maitrisee","boite" to t("cit.boite.$id"))).joinToString("\n"))
            }
            else -> return aide()
        }
    }
}

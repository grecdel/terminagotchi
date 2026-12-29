package fr.terminagotchi

/** Cit0 à cit5 et cit10 à cit15. Seul le profil du jeu change. Aucun chemin n'est résolu sur le téléphone. */
object CitadelleSimulee {
    private const val BASE = "citadelle/"
    private const val INTRUS = "citadelle/intrus.txt"
    private const val TOUR = "tour_de_guet.txt"
    private const val GARDE = "sentinelle:veilleurs"
    private const val REPONSE = "echo ? > intrus.txt"
    private val adresse = Regex("""echo ([0-9]{1,3}(?:\.[0-9]{1,3}){3}) > intrus\.txt""")

    private fun etat(j: Jeu) = j.module("citadelleSimulee")

    fun tourConfiee(j: Jeu) = etat(j).optString("tour") == GARDE
    fun nettoyee(j: Jeu) = etat(j).optBoolean("nettoyee")
    fun intrusTrouve(j: Jeu): Boolean {
        val ip = Citadelle.intrus()
        return ip.isNotEmpty() && DocumentsJeu.sorties(j)[INTRUS]?.trim() == ip
    }

    private fun noms(cle: String): List<String> {
        val a = Citadelle.donnees().optJSONArray(cle) ?: return emptyList()
        return (0 until a.length()).map { a.getString(it) }
    }

    /** Le repère précède les quatre premiers fichiers. Une copie par étape, même après reprise. */
    fun ronde(j: Jeu) {
        val e = etat(j)
        if (nettoyee(j)) return
        e.put("ronde", true)
        val ver = noms("ver")
        val avant = e.optInt("copies").coerceIn(0, ver.size)
        val apres = j.etape.coerceIn(avant, ver.size)
        for (i in avant until apres) j.dire(t("cit.ver.copie", "lieu" to ver[i].substringBeforeLast('/')), 12)
        e.put("copies", apres)
    }

    fun glitchs(j: Jeu): List<String> {
        val e = etat(j)
        if (nettoyee(j)) return VagueSimulee.glitchs(j)
        if (!e.optBoolean("ronde")) return emptyList()
        val ver = noms("ver")
        return (noms("glitchs") + ver.take(e.optInt("copies").coerceIn(0, ver.size))).sorted()
    }

    fun scellee(j: Jeu) = etat(j).optBoolean("lettreScellee")
    private fun lettre(j: Jeu) = t("cit.meuble.lettre", "nom" to j.nom)
    private fun vraie() = t("cit.meuble.vraie_lettre")
    private fun fausse() = t("cit.meuble.fausse_lettre", "lien" to Citadelle.donnees().optString("lien_faux"))

    fun carnet(j: Jeu) = buildString {
        val e = etat(j)
        appendLine(t("cit.meuble.carnet"))
        if (tourConfiee(j)) appendLine("[chown] $TOUR $GARDE (ok)")
        if (e.optBoolean("masque")) appendLine("[masque] 077 → 600 (ok)")
        if (e.optBoolean("facteur")) {
            val indices = Citadelle.bonsIndices(Histoire.graine(j))
            appendLine("[facteur] ${indices.joinToString(" ")} (ok)")
        }
        if (e.optBoolean("force")) appendLine("[force] exemples (ok)")
        append(BoitesSimulees.carnet(j))
        val vague = VagueSimulee.carnet(j)
        if (vague.isNotEmpty()) appendLine().appendLine(vague)
    }

    private fun listeDeMots() = Citadelle.mots().joinToString("\n", postfix = "\n")

    /** Le même tirage de jeu revient après reprise. Aucun mot du joueur ne sert d’entrée. */
    fun lexique(j: Jeu, ligne: String): String? {
        val liste = listeDeMots()
        if (ligne == "wc -l mots.txt") return "${liste.count { it == '\n' }} mots.txt"
        val mots = liste.lineSequence().filter { it.isNotBlank() }.distinct().toMutableList()
        if (mots.size < 4) return null
        PyHasard("cit12:${Histoire.graine(j)}").melanger(mots)
        val quatre = mots.take(4)
        if (ligne == "shuf -n 4 mots.txt") return quatre.joinToString("\n")
        if (ligne != "citadelle force") return null
        val fr = Langue.courante == "fr"
        val bilan = listOf(
            if (fr) "Exemples du jeu • Compare la longueur et le choix des mots."
            else "Game examples • Compare length and word choice.",
            t("cit.force.court", "exemple" to "Pixou!"),
            t("cit.force.mots4", "exemple" to quatre.joinToString("-")),
            t("cit.force.mots6"), t("cit.force.des6"),
            if (fr) "À liste égale, deux mots de plus offrent davantage de combinaisons. À longueur égale, une liste plus grande aussi."
            else "With the same list, two extra words give more combinations. For the same number of words, a larger list does too.",
            t("cit.force.morale"), t("cit.force.jamais")
        ).joinToString("\n")
        etat(j).put("force", true)
        return bilan
    }

    /** Coffre symbolique. Les clés ne sont que les deux choix fixes du scénario. */
    fun courrier(j: Jeu, c: Histoire.Courante, ligne: String): Commandes.Reponse {
        fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
        fun retour(s: String, pause: Boolean = false, code: Int = 0) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur = Commandes.BLEU, sansTour = pause, code = code)
        fun aide() = retour(tr("Relis la consigne avec +.", "Review the task with +."), true)
        val modele = Commandes.modeleLettre(ligne) ?: return aide()
        val k = c.etapes.indexOfFirst { it.cmd == modele }
        if (k !in 0..j.etape) return aide()
        val lecture = k < j.etape
        val e = etat(j)
        if (c.id == "cit10") {
            // Une ancienne sauvegarde peut avoir atteint la deuxième clé sans marqueur virtuel.
            if (k == 1) {
                if (!lecture) e.put("lettreScellee", true)
                return retour("🔒 lettre.enc", lecture)
            }
            if (k !in 2..3) return aide()
            if (!lecture && !scellee(j)) e.put("lettreScellee", true)
            return if (k == 2) retour(tr("🔒 Clé d’exemple incorrecte.", "🔒 Incorrect sample key."), lecture, 1)
                else retour(lettre(j), lecture)
        }
        if (c.id != "cit11") return aide()
        return when (k) {
            0 -> {
                val diff = Citadelle.diffLignes(vraie().lines(), fausse().lines())
                retour(diff, lecture, if (diff.isEmpty()) 0 else 1)
            }
            1 -> retour(Port.page("courrier").second, lecture)
            2 -> retour(Citadelle.lignesFacteur(j, emptyList()).joinToString("\n"), lecture)
            3 -> {
                if (lecture || ligne == modele) return retour(t("cit.facteur.aide"), true)
                val choix = ligne.split(' ').drop(2).map { it.toInt() }.sorted()
                if (choix.distinct().size != 3)
                    return retour(tr("Choisis trois numéros différents.", "Pick three different numbers."), true)
                val bons = Citadelle.bonsIndices(Histoire.graine(j))
                if (choix != bons) return retour(t("cit.facteur.faux", "n" to choix.count { it in bons }) +
                    "\n" + t("cit.indice.facteur"), true)
                e.put("facteur", true)
                retour("✔ " + t("cit.facteur.ok"))
            }
            else -> aide()
        }
    }

    fun documents(j: Jeu): Map<String, String?> {
        val e = etat(j)
        val docs = linkedMapOf<String, String?>()
        docs[BASE + Citadelle.CARNET] = carnet(j)
        docs[BASE + "mots.txt"] = listeDeMots()
        docs[BASE + "lettre.txt"] = lettre(j)
        docs[BASE + "lettre.enc"] = if (scellee(j)) "🔒" else null
        docs[BASE + "vraie_lettre.txt"] = vraie()
        docs[BASE + "lettre_du_facteur.txt"] = fausse()
        docs[BASE + "regle_d_or.txt"] = t("cit.meuble.regle", "nom" to j.nom)
        docs[BASE + "coffre.txt"] = t("cit.meuble.coffre")
        docs[BASE + "ronde.sh"] = "#!/bin/sh\necho \"" + t("cit.meuble.ronde") + "\"\n"
        docs[BASE + "habitants.txt"] = Citadelle.HABITANTS.joinToString("\n", postfix = "\n")
        docs[BASE + "groupes.txt"] = Citadelle.GROUPES.joinToString("\n", postfix = "\n")
        docs[BASE + TOUR] = t("cit.meuble.tour")
        docs[BASE + "journaux/acces.log"] = Citadelle.journal().joinToString("\n", postfix = "\n")
        docs[BASE + "carnet_secret.txt"] = if (e.optBoolean("secret")) "" else null
        docs[INTRUS] = DocumentsJeu.sorties(j)[INTRUS]
        for (f in noms("decor")) docs[BASE + f] = t("cit.decor", "lieu" to f.substringBeforeLast('/'))
        docs[BASE + "repere.txt"] = if (e.optBoolean("ronde")) t("cit.meuble.repere") else null
        val visibles = glitchs(j)
        for (f in noms("glitchs") + noms("ver")) {
            docs[BASE + f] = if (f in visibles) t("cit.meuble.glitch") else null
        }
        docs.putAll(VagueSimulee.documents(j))
        docs.putAll(GardeSimulee.documents(j))
        docs.putAll(BoitesSimulees.documents(j))
        return docs
    }

    fun mode(j: Jeu, rel: String): String? {
        if (rel.startsWith("citadelle/boites/")) return BoitesSimulees.mode(j, rel)
        val e = etat(j)
        return when (rel) {
            BASE + "secrets_du_pont_levis.txt" -> VagueSimulee.mode(j)
            BASE + "cadeau.sh" -> if (GardeSimulee.desarme(j)) "-rw-r--r--" else "-rwxr-xr-x"
            BASE + "coffre.txt" -> if (e.optBoolean("coffre")) "-rw-------" else "-rw-r--r--"
            BASE + "ronde.sh" -> if (e.optBoolean("rondeExecutable")) "-rwxr--r--" else "-rw-r--r--"
            BASE + "carnet_secret.txt" -> if (e.optBoolean("secret")) "-rw-------" else null
            BASE + TOUR -> "-rw-r--r--"
            else -> null
        }
    }

    private fun chown(j: Jeu): String {
        val avant = if (tourConfiee(j)) GARDE else "gardien:gardiens"
        etat(j).put("tour", GARDE)
        return listOf("🏰 " + t("cit.chown.titre"),
            t("cit.chown.avant") + " -rw-r--r-- " + avant.replace(':', ' ') + " " + TOUR,
            t("cit.chown.apres") + " -rw-r--r-- " + GARDE.replace(':', ' ') + " " + TOUR,
            t("cit.chown.simule")).joinToString("\n")
    }

    fun repondre(j: Jeu, modele: String, ligne: String): Commandes.Reponse {
        fun refus() = Commandes.Reponse("🔒 " + t("term.aide_pour_aide"), sansTour = true)
        if (ligne != modele && modele != REPONSE) return refus()
        val e = etat(j)
        val texte = when (modele) {
            "chmod 600 coffre.txt" -> {
                e.put("coffre", true)
                "-rw------- coffre.txt"
            }
            "chmod u+x ronde.sh" -> {
                e.put("rondeExecutable", true)
                "-rwxr--r-- ronde.sh"
            }
            "grep veilleurs groupes.txt" ->
                DocumentsJeu.lignes(Citadelle.GROUPES.joinToString("\n"), "veilleurs").joinToString("\n")
            "citadelle chown sentinelle:veilleurs tour_de_guet.txt" -> chown(j)
            "umask" -> "0077"
            "(umask 077; touch carnet_secret.txt)" -> {
                e.put("secret", true)
                "-rw------- carnet_secret.txt"
            }
            "citadelle masque 077" -> {
                e.put("masque", true)
                Citadelle.masque(j, "077").joinToString("\n")
            }
            "tail -n 5 journaux/acces.log" -> Citadelle.journal().takeLast(5).joinToString("\n")
            "grep -c ECHEC journaux/acces.log" ->
                DocumentsJeu.lignes(Citadelle.journal().joinToString("\n"), "ECHEC").size.toString()
            "grep ECHEC journaux/acces.log | cut -d \" \" -f 4 | sort | uniq -c | sort -n" ->
                Citadelle.echecs().entries.sortedWith(compareBy({ it.value }, { it.key }))
                    .joinToString("\n") { it.value.toString() + " " + it.key }
            REPONSE -> {
                if (ligne == REPONSE) return Commandes.Reponse(t("cit.indice.trou"), sansTour = true)
                val ip = adresse.matchEntire(ligne)?.groupValues?.get(1) ?: return refus()
                if (ip.split('.').any { it.toInt() > 255 }) return refus()
                DocumentsJeu.ecrire(j, INTRUS, ip + "\n")
                ip + " → intrus.txt"
            }
            "find . -name \"*.glitch\"", "find . -newer repere.txt" ->
                DocumentsJeu.chercher(documents(j).filterValues { it != null }, "", ".glitch").joinToString("\n") { "./" + it.removePrefix(BASE) }
            "find . -name \"*.glitch\" -delete" -> {
                if (!e.optBoolean("ronde")) return refus()
                e.put("nettoyee", true)
                "✓ *.glitch → 0"
            }
            else -> return refus()
        }
        return Commandes.Reponse(texte)
    }
}

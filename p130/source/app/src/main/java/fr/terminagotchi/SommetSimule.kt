package fr.terminagotchi

/** Les scripts affichés sont des textes. Aucun interpréteur, même pour le nom avec espaces. */
object SommetSimule {
    private const val BORD = "carnet de bord.txt"
    private const val STRICT = "set -euo pipefail"
    private const val COPIE = "cp \$carnet coffre/"
    private const val CORRIGE = "cp \"\$carnet\" coffre/"

    private fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    private fun retour(texte: String, code: Int = 0, pause: Boolean = false) =
        Commandes.Reponse("Simulation • Termina\n$texte", couleur=Commandes.BLEU, code=code, sansTour=pause)
    private fun aide() = retour(tr("Relis la consigne avec +. Tes documents sont conservés.",
        "Read the task again with +. Your documents are safe."), pause=true)

    fun repondre(j: Jeu, id: String, modele: String, ligne: String): Commandes.Reponse {
        if (!Commandes.modeleSommet(ligne)) return aide()
        if (id == "som7") return finalSommet(j,modele,ligne)
        if (id == "som5") return diagnostic(j,modele,ligne)
        if (id == "som6") return boussole(j,modele,ligne)
        if (id == "som3" || id == "som4") return inscriptions(j,id,modele,ligne)
        if (modele != ligne) return aide()
        return when (id) {
            "som1" -> fragile(j,ligne)
            "som2" -> bivouac(j,ligne)
            else -> aide()
        }
    }

    private fun fragile(j: Jeu, ligne: String): Commandes.Reponse {
        if (ligne == "sommet fragile") return retour(Sommet.commande(j,"fragile"))
        val texte = Sommet.lire(j,"fragile.sh") ?: return aide()
        val bord = Sommet.lire(j,BORD)?.takeIf { it.isNotEmpty() } ?: return aide()
        val strict = Sommet.fragileSet(j)
        val guillemets = Sommet.fragileGuillemets(j)
        val lignes = texte.lines()
        if (lignes.count { it == COPIE || it == CORRIGE } != 1 || "carnet=\$1" !in lignes) return aide()
        val modification = when (ligne) {
            "sed -i '2i set -euo pipefail' fragile.sh" ->
                if (!strict && COPIE in lignes) texte.replaceFirst("\n","\n$STRICT\n") else return aide()
            "sed -i 's/cp \$carnet/cp \"\$carnet\"/' fragile.sh" ->
                if (strict && COPIE in lignes) lignes.joinToString("\n") { if (it == COPIE) CORRIGE else it } else return aide()
            else -> null
        }
        if (modification != null) {
            Sommet.ecrire(j,"fragile.sh",modification)
            return retour(modification.trimEnd())
        }
        if (ligne == "echo \$?") {
            val precedent = j.extra.optJSONObject("sommet")?.optInt("retourFragile",-1) ?: -1
            return if (precedent in 0..1) retour(precedent.toString()) else aide()
        }
        if (ligne == "sh fragile.sh") {
            if (!strict) return aide()
            return retour("1: unbound variable\n"+tr("Il manque le nom du carnet.", "The notebook name is missing."),1)
        }
        if (!ligne.startsWith("sh fragile.sh \"$BORD\"")) return aide()
        val succes = t("som.sc.fragile.ok")+" "+BORD
        if (!guillemets) {
            val erreurs = BORD.split(' ').joinToString("\n") {
                "cp: $it — "+tr("introuvable","not found")
            }
            // Le dernier echo réussit et masque l'échec initial. Avec -e, seul le echo extérieur reste.
            Sommet.etat(j).put("retourFragile",if (strict) 1 else 0)
            return if (strict) retour(erreurs+"\n1") else retour(erreurs+"\n"+succes)
        }
        if (!strict || j.etape != 8) return aide()
        Sommet.ecrire(j,"coffre/$BORD",bord)
        Sommet.etat(j).put("retourFragile",0)
        return retour(succes)
    }

    private fun bivouac(j: Jeu, ligne: String): Commandes.Reponse {
        if (ligne == "sommet bivouac") return retour(Sommet.commande(j,"bivouac"))
        val anciens = Sommet.brouillons(j)
        val ration = t("som.sc.ration")
        fun temporaire(): String = (1..(anciens.size+1)).asSequence()
            .map { "brouillon."+it.toString().padStart(6,'0') }.first { it !in anciens }
        if (!Sommet.dansCarnet(j,"bivouac")) return aide()
        when (ligne) {
            "sh sale.sh" -> {
                if (Sommet.lire(j,"sale.sh") == null) return aide()
                Sommet.ecrire(j,temporaire(),"$ration 1\n")
                return retour(t("som.sc.sale.panne"),1)
            }
            "ls brouillon.*" -> return if (anciens.isEmpty()) aide() else retour(anciens.joinToString("\n"))
            "ls brouillon.* | wc -l" -> return retour(anciens.size.toString())
            "rm brouillon.*" -> {
                if (!Sommet.sac(j) || anciens.isEmpty()) return aide()
                Sommet.effacerBrouillons(j)
                return retour(tr("Brouillons rangés. Le sac est intact.", "Drafts cleared. The bag is intact."))
            }
        }
        if (Sommet.lire(j,"bivouac.sh") == null) return aide()
        if (ligne == "sh bivouac.sh -x") return retour(t("som.sc.bivouac.usage","sh" to "sh"),2)
        if (ligne != "sh bivouac.sh -n 3") return aide()
        val n = ligne.substringAfterLast(' ').toInt()
        val nom = temporaire()
        try {
            Sommet.ecrire(j,nom,(1..n).joinToString("\n",postfix="\n") { "$ration $it" })
            Sommet.ecrire(j,"sac.txt",Sommet.lire(j,nom) ?: return aide())
            return retour(t("som.sc.bivouac.ok")+" "+n)
        } finally {
            // trap EXIT ne concerne que le brouillon de cette invocation.
            Sommet.effacerBrouillon(j,nom)
        }
    }

    // Seuls les modèles de la leçon sont des opérations. Une relecture ne consomme aucun tour.
    private fun inscriptions(j: Jeu, id: String, modele: String, ligne: String): Commandes.Reponse {
        if (id == "som3" && ligne == "wc -l alertes.txt" && j.etape >= 7) {
            val alertes = Sommet.lire(j,"alertes.txt") ?: return aide()
            return retour(alertes.count { it == '\n' }.toString()+" alertes.txt",pause=true)
        }
        val reponse = modele.endsWith(" ?") && ligne.startsWith(modele.dropLast(1))
        val relire = ligne != modele && !reponse
        val k = if (relire) Histoire.etapes(j,id).take(j.etape).indexOfFirst { it.cmd == ligne } else j.etape
        if (relire && k !in (if (id == "som3") listOf(1,2,3,5) else listOf(1,2,3))) return aide()
        if (k == 0) {
            val atelier = if (id == "som3") "journal" else "eboulis"
            val graine = Sommet.graine(j)
            if (id == "som3") Sommet.ecrire(j,"journal.log",Sommet.journalTexte(graine))
            else for ((nom,pierre) in Sommet.eboulis(graine))
                Sommet.ecrire(j,"eboulis/$nom",Sommet.contenuPierre(pierre.first,pierre.second))
            Sommet.noter(j,atelier,"pose (ok)")
            return retour(t("som.$atelier.titre")+"\n\n"+t("som.$atelier.texte"))
        }
        return if (id == "som3") journal(j,k,ligne,relire) else eboulis(j,k,ligne,relire)
    }

    private fun verifier(j: Jeu, ligne: String, cle: String, attendu: String, message: String): Commandes.Reponse {
        val saisie = Sommet.asciiId(ligne.removePrefix("sommet $cle "))
        if (saisie == "?") return retour(t("som.$cle.aide"),pause=true)
        val valeur = if (cle == "lourd") saisie.removeSuffix(".txt") else saisie
        if (valeur != attendu) return retour(t("som.indice.rep.$cle"),pause=true)
        Sommet.noter(j,cle,"$attendu (ok)")
        return retour("✔ $message")
    }

    private fun journal(j: Jeu, k: Int, ligne: String, relire: Boolean): Commandes.Reponse {
        val texte = Sommet.lire(j,"journal.log") ?: return aide()
        val lignes = texte.removeSuffix("\n").lines()
        fun lecture(s: Any) = retour(s.toString(),pause=relire)
        fun datees() = lignes.count { Sommet.DATE.matchesAt(it,0) }
        fun mentions() = lignes.count { "ALERTE" in it || "ERREUR" in it }
        if (k == 1) return lecture(lignes.take(5).joinToString("\n"))
        if (k == 2) return lecture(datees())
        if (k == 3 || k == 4) {
            val n = Sommet.DATE.findAll(texte).map { it.value }.toSet().size
            if (k == 3) return lecture(n)
            return verifier(j,ligne,"dates",n.toString(),t("som.dates.ok","n" to n,"lignes" to datees()))
        }
        if (k == 5) return lecture(mentions())
        val alertes = lignes.filter { Sommet.ALERTE_ANCREE.containsMatchIn(it) }
        val sortie = alertes.joinToString("") { it+"\n" }
        if (k == 6) {
            Sommet.ecrire(j,"alertes.txt",sortie)
            return retour("alertes.txt")
        }
        if (Sommet.lire(j,"alertes.txt") != sortie) return aide()
        if (k == 7) return verifier(j,ligne,"alertes",alertes.size.toString(),
            t("som.alertes.ok","n" to alertes.size,"partout" to mentions()))
        if (k == 8) return lecture(alertes.joinToString("\n") { Sommet.dateFr(it) })
        return aide()
    }

    private fun eboulis(j: Jeu, k: Int, ligne: String, relire: Boolean): Commandes.Reponse {
        val docs = Sommet.documents(j)
        val poids = linkedMapOf<String,Int>()
        for (rel in Sommet.eboulis(Sommet.graine(j)).keys) {
            val nom = "eboulis/$rel"
            val contenu = docs["sommet/$nom"] ?: return aide()
            poids[nom] = contenu.toByteArray().size
        }
        if (poids.isEmpty()) return aide()
        val classement = poids.entries.sortedWith(compareByDescending<Map.Entry<String,Int>> { it.value }.thenBy { it.key })
        val total = poids.values.sum()
        return when (k) {
            1 -> retour(poids.keys.joinToString("\n"),pause=relire)
            2 -> {
                // Sans -0, xargs coupe aussi aux espaces. wc ne mesure que les noms encore valides.
                val fragments = poids.keys.flatMap { it.split(' ') }
                val erreurs = fragments.filterNot { it in poids }
                val lus = fragments.filter { it in poids }
                val resultat = erreurs.map { "wc: $it — "+tr("introuvable","not found") } +
                    lus.map { poids.getValue(it).toString()+" "+it } +
                    (lus.sumOf { poids.getValue(it) }.toString()+" total") + t("som.indice.zero")
                retour(resultat.joinToString("\n"),if (erreurs.isEmpty()) 0 else 123,relire)
            }
            3 -> retour((listOf("$total total") + classement.take(5).map { it.value.toString()+" "+it.key })
                .joinToString("\n"),pause=relire)
            4 -> {
                val pierre = classement.first()
                val nom = pierre.key.substringAfterLast('/').removeSuffix(".txt")
                verifier(j,ligne,"lourd",nom,t("som.lourd.ok","nom" to nom,"taille" to pierre.value))
            }
            5 -> retour("pierres : "+poids.size)
            else -> aide()
        }
    }

    // Le texte affiché peut survivre à un changement de langue. Seules les versions
    // déposées ou corrigées par le scénario ont un effet, sans interpréter leur contenu.
    private fun empreinte(s: String) = java.security.MessageDigest.getInstance("SHA-256")
        .digest(s.toByteArray()).joinToString("") { "%02x".format(it) }

    private fun enregistrer(j: Jeu, nom: String, texte: String) {
        Sommet.ecrire(j,nom,texte)
        Sommet.etat(j).put("version:$nom",empreinte(texte))
    }

    private fun version(j: Jeu, nom: String): String? {
        val texte = Sommet.lire(j,nom) ?: return null
        return texte.takeIf { j.extra.optJSONObject("sommet")?.optString("version:$nom") == empreinte(it) }
    }

    private fun diagnostic(j: Jeu, modele: String, ligne: String): Commandes.Reponse {
        val k = j.etape
        val relecture = ligne != modele && !(modele.endsWith(" ?") && ligne.startsWith(modele.dropLast(1)))
        if (relecture && !((k in 2..3 && ligne == "sh -n casse.sh") ||
                (k in 6..8 && ligne == "sh boucle.sh") || (k in 7..8 && ligne == "sh -x boucle.sh"))) return aide()
        if (k == 0) {
            for (nom in listOf("casse","boucle")) enregistrer(j,"$nom.sh",Sommet.script(nom,"sh"))
            Sommet.noter(j,"casse","pose (ok)")
            return retour(t("som.casse.titre")+"\n"+t("som.casse.texte")+"\n"+t("som.tel.raconte","outil" to "shellcheck"))
        }
        val casse = version(j,"casse.sh") ?: return aide()
        val boucle = version(j,"boucle.sh") ?: return aide()
        val regles = Sommet.donnees().getJSONObject("casse")
        val faute = regles.getInt("ligne")
        val signale = regles.getJSONArray("signale")
        val numeros = (0 until signale.length()).map { signale.getInt(it).toString() }
        if (ligne == "sh -n casse.sh") {
            val repere = "casse.sh: line "+numeros.last()
            return retour(repere+tr(" · « fi » inattendu", " · unexpected ‘fi’"),2,relecture)
        }
        if (k == 2) {
            val numero = ligne.substringAfterLast(' ')
            return verifier(j,ligne,"ligne",if (numero in numeros) numero else numeros.last(),
                t("som.ligne.ok","ligne" to faute))
        }
        if (k == 3) {
            val lignes = casse.lines().toMutableList()
            val condition = lignes.getOrNull(faute-1) ?: return aide()
            if (!condition.trim().startsWith("if ") || !condition.endsWith("]")) return aide()
            lignes[faute-1] = "$condition; then"
            enregistrer(j,"casse.sh",lignes.joinToString("\n"))
            return retour(lignes[faute-1])
        }
        if (!Sommet.casseOk(j)) return aide()
        if (k == 4) {
            var marches = 0
            val sortie = mutableListOf<String>()
            for (etage in 1..4) {
                marches += etage * 10
                if (marches > 50) sortie.add(t("som.sc.casse.plus")+" $etage")
            }
            return retour((sortie + (t("som.sc.total")+" $marches")).joinToString("\n"))
        }
        val regle = Sommet.donnees().getJSONObject("boucle")
        val erreur = regle.getString("faute")
        if (ligne == "sh boucle.sh" || ligne == "sh -x boucle.sh") {
            return retour(cumul(boucle,ligne.startsWith("sh -x ")) ?: return aide(),pause=relecture)
        }
        if (k == 7) return verifier(j,ligne.replace("bug $","bug "),"bug",erreur,
            t("som.bug.ok","juste" to regle.getInt("juste")))
        if (k == 8) {
            val corrige = boucle.replace("$erreur=","total=")
            if (corrige == boucle) return aide()
            val sortie = cumul(corrige,false) ?: return aide()
            enregistrer(j,"boucle.sh",corrige)
            return retour(sortie)
        }
        if (k == 9 && Sommet.boucleOk(j)) {
            Sommet.noter(j,"strace","lu (ok)")
            return retour(t("som.strace.titre")+"\n"+t("som.strace.texte"))
        }
        return aide()
    }

    private fun cumul(texte: String, trace: Boolean): String? {
        val affectation = texte.lines().singleOrNull { it.endsWith("=\$((total + alt))") } ?: return null
        val cible = affectation.substringBefore('=').trim()
        if (cible !in setOf("totl","total")) return null
        var total = 0
        val sortie = mutableListOf<String>()
        for (alt in listOf(1200,1850,2400)) {
            val somme = total + alt
            if (trace) sortie.add("+ $cible=$somme")
            if (cible == "total") total = somme
        }
        sortie.add(t("som.sc.boucle.cumul")+" $total")
        return sortie.joinToString("\n")
    }

    private fun boussole(j: Jeu, modele: String, ligne: String): Commandes.Reponse {
        val graine = Sommet.graine(j)
        val (cap,pas) = Sommet.mission(graine)
        val lieu = Sommet.lieu(graine,cap,pas)
        if (ligne == "sommet boussole") {
            if (j.etape == 0) {
                enregistrer(j,"boussole.sh",Sommet.scriptBoussole(graine,"sh"))
                Sommet.noter(j,"boussole","$cap $pas $lieu pose (ok)")
            }
            return retour(listOf(t("som.boussole.titre"),t("som.boussole.texte","cap" to cap,"pas" to pas),
                t("som.tel.raconte","outil" to "man, apropos"),t("som.sections.texte")).joinToString("\n"),pause=j.etape != 0)
        }
        if (j.etape == 0 || version(j,"boussole.sh") == null) return aide()
        if (ligne == "sh boussole.sh --help") return retour(Sommet.aideBoussole("sh"),pause=j.etape != 1)
        if (j.etape == 2 && ligne.startsWith("sh boussole.sh -c ")) {
            if (ligne == modele) return retour(Sommet.aideBoussole("sh"),pause=true)
            if (ligne != "sh boussole.sh -c $cap -p $pas") return retour(t("som.indice.rep.arrivee"),pause=true)
            Sommet.ecrire(j,"arrivee.txt","$lieu\n")
            return retour(t("som.sc.boussole.arrive")+" $lieu")
        }
        if (j.etape == 3 && ligne.startsWith("sommet arrivee ") && Sommet.arriveeOk(j))
            return verifier(j,ligne,"arrivee",lieu,t("som.arrivee.ok","lieu" to lieu))
        if (j.etape == 4 && ligne == modele) {
            val extrait = listOf("-c, --count","-o, --only-matching  "+tr("Afficher seulement les correspondances.",
                "Show only the matched text."),"-v, --invert-match")
            return retour(extrait.filter { "-o" in it }.joinToString("\n"))
        }
        return aide()
    }

    private const val PORTE = "ctf/porte_ouverte.txt"
    private const val RECORD = "record_ctf_actions"

    private fun finalSommet(j: Jeu, modele: String, ligne: String): Commandes.Reponse {
        val etape = j.etape
        val graine = Sommet.graine(j)
        val lectures = Histoire.etapes(j,"som7").indexOfFirst { it.cmd == ligne }
        val relire = lectures in 1..3 && lectures < etape
        val reponse = modele.endsWith(" ?") && ligne.startsWith(modele.dropLast(1))
        if (ligne != modele && !relire && !reponse) return aide()
        if (etape == 0) {
            for ((nom,texte) in Sommet.fichiersCtf(graine,"sh")) enregistrer(j,nom,texte)
            Sommet.etat(j).put("depart_actions",j.total)
            Sommet.noter(j,"ctf","pose (ok)")
            val mondes = Sommet.mondesAuPalier(j).joinToString(", ") { Histoire.nomChapitre(it.second) }
            val consigne = t("som.ctf.texte","mondes" to mondes)
                .replace("Le chrono tourne !","Le jeu compte tes actions.")
                .replace("The clock is running!","The game counts your actions.")
            return retour(t("som.ctf.titre")+"\n"+consigne)
        }
        if (relire || etape <= 5) {
            val registre = version(j,"ctf/registre.log") ?: return aide()
            val premier = Regex("fragment1=[a-z]+").findAll(registre).singleOrNull()?.value ?: return aide()
            val cache = Sommet.documents(j).keys.singleOrNull {
                it.startsWith("sommet/ctf/") && it.endsWith(".frag")
            }?.removePrefix("sommet/") ?: return aide()
            val second = version(j,cache)?.trimEnd() ?: return aide()
            if (version(j,"ctf/porte.sh") == null) return aide()
            val fragments = Sommet.fragments(graine)
            if (premier != "fragment1="+fragments[0] || second != "fragment2="+fragments[1]) return aide()
            val modeEmploi = t("som.sc.porte.usage","sh" to "sh")+"\n"+t("som.sc.porte.cle")
            when (lectures) {
                1 -> return retour(premier,pause=relire)
                2 -> return retour(second,pause=relire)
                3 -> return retour(modeEmploi,pause=relire)
            }
            val troisieme = "fragment3="+fragments[2]
            if (etape == 4) {
                val cle = ligne.substringAfterLast(' ')
                if (cle == "?") return retour(modeEmploi,pause=true)
                if (cle != premier.substringAfter('=')) return retour(t("som.sc.porte.non"),pause=true)
                enregistrer(j,PORTE,troisieme+"\n")
                return retour(troisieme)
            }
            if (etape != 5 || version(j,PORTE) != troisieme+"\n") return aide()
            val rep = ligne.removePrefix("sommet drapeau ")
            if (rep == "?") return retour(t("som.drapeau.aide"),pause=true)
            if (!Sommet.drapeauOk(graine,rep)) return retour(t("som.indice.rep.drapeau"),pause=true)
            val etat = Sommet.etat(j)
            val depart = etat.optInt("depart_actions",-1)
            if (depart !in 0..j.total) return aide()
            val actions = j.total - depart + 1
            etat.put(RECORD,minOf(actions,etat.optInt(RECORD,Int.MAX_VALUE)))
            etat.remove("depart_actions")
            val drapeau = Sommet.drapeau(graine)
            Sommet.noter(j,"drapeau","$drapeau (ok)")
            val texte = t("som.drapeau.ok","drapeau" to drapeau)+"\n$actions actions"
            val bonus = Recompenses.exploit(j,"sommet.trois_mondes",j.dernierTick/1000)
            return retour(if (bonus == null) texte else texte+"\n"+bonus)
        }
        if (!Sommet.dansCarnet(j,"drapeau")) return aide()
        return when (etape) {
            6 -> {
                val possibles = Entrainement.TYPES.keys.filter { Entrainement.typePossible(j,it) }
                val types = Sommet.defiTypes(empreinte("sommet-local:$graine"),possibles)
                Sommet.etat(j).put("defi_local",org.json.JSONArray(types))
                val titres = types.mapIndexed { i,typ -> (i+1).toString()+". "+t("ent.type.$typ.titre") }
                retour((listOf(tr("Défi local","Local challenge")) + titres +
                    tr("Vise l’or ou le diamant pour chaque exercice.","Aim for gold or diamond in each exercise.")).joinToString("\n"))
            }
            7 -> retour(Entrainement.ecranGrades())
            8 -> {
                val record = Sommet.etat(j).optInt(RECORD)
                val records = j.extra.optJSONObject("entrainement")?.optJSONObject("records")
                val types = Entrainement.TYPES.keys.filter { records?.has(it) == true }
                val salle = tr("Records d’entraînement","Training records")+" · "+types.size
                retour(t("som.records.titre")+"\nCTF · $record actions\n"+salle)
            }
            else -> aide()
        }
    }
}

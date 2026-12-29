package fr.terminagotchi

/** La tour ne voit que les exemples embarqués et le graphe du Port. */
object OndesSimulees {
    private fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    fun confidentialite() = tr(
        "Les radios et les canaux sont inventés. Termina ne lit rien sur ton téléphone et n’émet aucun signal.",
        "The radios and channels are made up. Termina reads no phone data and sends no signals.")

    fun documents(j: Jeu) = mapOf(
        "ondes/plan_de_la_tour.txt" to ("📡 " + Histoire.nomChapitre("ondes") + "\n" + confidentialite() +
            "\n" + tr("Explore les vagues, classe les fréquences puis trouve un autre chemin pendant la tempête.",
                "Explore waves, sort frequencies and find another route during the storm.") +
            "\nondes onde · ondes spectre · ondes vallee · mesh-route · ondes avions\n"),
        "ondes/"+Ondes.CARNET to Ondes.carnet(j),
        "ondes/capteurs_exemple.json" to Ondes.capteursTexte()
    )

    // Les trois expressions du catalogue sont des opérations entières, sans évaluateur.
    private val mesures = mapOf(
        "echo \$((300000000 / 2400000))" to { 300_000_000L / 2_400_000L },
        "echo \$((4096 * 1000000 / 125000))" to { Ondes.dureeSymboleUs(12) },
        "echo \$((3600 * 1 / 100))" to { Ondes.budgetUs() / 1_000_000L }
    )
    private val temperatures = Regex("\"temperature_C\": [-0-9.]*")

    // Ne pas enregistrer une coupure qui rendrait le défi impossible à terminer.
    private fun possible(cible: String, coupes: List<String>): Boolean {
        if (coupes.size == Ondes.coupesDefi()) return Ondes.envoi(cible,coupes).ok
        val route = Ondes.route("camp",cible,coupes) ?: return false
        return route.drop(1).dropLast(1).any { possible(cible,coupes+it) }
    }

    fun repondre(j: Jeu, ligne: String): Commandes.Reponse {
        fun retour(texte: String, pause: Boolean = false) =
            Commandes.Reponse("Simulation • Termina\n$texte", couleur=Commandes.BLEU, sansTour=pause)
        fun aide() = retour(tr("Relis la consigne avec +. Tu peux réessayer.",
            "Read the task with + and try again."),true)
        val id = Histoire.leconId(j) ?: return aide()
        if (!Shell.educatif || id !in Ondes.IDS || !Commandes.modeleOndes(ligne)) return aide()
        val modele = Histoire.etapes(j,id).getOrNull(j.etape)?.cmd ?: return aide()
        if (modele.startsWith("ondes ") && " ?" in modele) {
            val question = modele.substringBefore(" ?")
            if (ligne != question && !ligne.startsWith("$question ")) return aide()
            val cle = question.substringAfter(' ')
            val texte = Ondes.commande(j,ligne.removePrefix("ondes "),Ondes.dossier(j))
            return retour(texte,ligne == modele || ligne == question || !Ondes.dansCarnet(j,cle))
        }
        if (id == "on8" && j.etape > 0) {
            val cible = Ondes.etat(j).optString("cible")
            if (cible != Ondes.defiCible(Histoire.graine(j))) return aide()
            val cs = Ondes.coupes(j)
            if (cs.size != Ondes.defiCoupes(j) || cs.distinct().size != cs.size) return aide()
            if (modele == "mesh-coupe ?") {
                if (!ligne.startsWith("mesh-coupe ") || cs.size >= Ondes.coupesDefi()) return aide()
                val relais = ligne.substringAfter(' ')
                val chemin = Ondes.route("camp",cible,cs) ?: return aide()
                if (relais !in chemin.drop(1).dropLast(1) || !possible(cible,cs+relais))
                    return retour(tr("Choisis un relais sur le trajet qui laisse un détour possible.",
                        "Choose a relay on the route that leaves a possible detour.") + "\n" + Ondes.ligneChemin(chemin),true)
                return retour(Ondes.lignesCoupe(j,listOf(relais)).joinToString("\n"))
            }
            if (ligne != "mesh-envoie $cible \"SOS\"" || cs.size != Ondes.coupesDefi() || !Ondes.envoi(cible,cs).ok)
                return retour(tr("Vérifie le nom de la cible", "Check the target name") + " · $cible",true)
            return retour(Ondes.lignesEnvoie(j,listOf(cible,"SOS")).joinToString("\n"))
        }
        if (ligne != modele) return aide()
        mesures[modele]?.let { return retour(it().toString()) }
        if (modele.startsWith("grep -o ")) {
            val exemple = Ondes.capteursTexte()
            return retour(temperatures.findAll(exemple).joinToString("\n") { it.value })
        }
        val texte = Ondes.commande(j,modele.removePrefix("ondes "),Ondes.dossier(j))
        return retour(texte)
    }
}

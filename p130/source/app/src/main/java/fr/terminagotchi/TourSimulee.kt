package fr.terminagotchi

import java.io.File

/** Cartes de démonstration. Le dossier est seulement comparé au chemin attendu. */
object TourSimulee {
    fun repondre(j: Jeu, ici: File, ligne: String): Commandes.Reponse {
        val fr = Langue.courante == "fr"
        fun tr(f: String, a: String) = if (fr) f else a
        fun refus(s: String = tr("Consulte la mission avec +.", "Check the mission with +.")) =
            Commandes.Reponse("🔒 $s", couleur = Commandes.ORANGE, sansTour = true)
        val c = Histoire.leconCourante(j) ?: return refus()
        if (c.chap.id !in setOf("tour", "telephone") || j.niveau < c.niveau) return refus()
        if (ici != File(j.terrain, c.chap.piece))
            return refus(tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi/" + c.chap.piece)
        val lecture = ligne != c.etapes[j.etape].cmd
        if (lecture && c.etapes.take(j.etape).none { it.cmd == ligne } &&
            c.chap.lecons.takeWhile { it != c.id }.none { id ->
                id in Histoire.faits(j) && Histoire.etapes(j,id).any { it.cmd == ligne }
            }) return refus()

        // Une relecture explique l’étape passée sans réappliquer son effet.
        fun effet(cle: String, valeur: Any, texte: String) : Commandes.Reponse {
            if (!lecture) j.module("tourSimulee").put(cle, valeur)
            val titre = if (lecture) tr("Relecture", "Replay") else tr("Exercice", "Exercise")
            return Commandes.Reponse("Simulation • Termina\n$titre · $texte",
                couleur = Commandes.BLEU, sansTour = lecture)
        }
        return when (ligne) {
            "ping -c 3 example.com" -> effet("ping", 3,
                (1..3).joinToString("\n") { "example.com seq=$it · ${it+1} ms" } +
                    tr("\n3 réponses sur 3 · 0% de perte", "\n3 replies out of 3 · 0% loss"))
            "web example.com" -> effet("web", "example.com", "example.com · " +
                tr("Page de démonstration de la Tour", "Tower demonstration page"))
            "lampe on", "lampe off" -> {
                val on = ligne == "lampe on"
                effet("lampe", on, tr("Lampe", "Lamp") + if (on) " ON" else " OFF")
            }
            "vibre 300" -> effet("vibration", 300, tr("Impulsion de 300 ms", "300 ms pulse"))
            "batterie" -> effet("batterie", 75, "▰▰▰▱ 75%")
            "applis" -> effet("applis", "Atlas, Radio, Parametres", "Atlas, Radio, Parametres")
            "ouvre parametres" -> effet("ouvre", "Parametres", "Parametres · " +
                tr("Écran du jardin", "Garden screen"))
            "web wikipedia.org" -> effet("web", "wikipedia.org", "wikipedia.org · " +
                tr("Encyclopédie • Une tour est une construction haute.", "Encyclopedia • A tower is a tall structure."))
            "carte tour eiffel" -> effet("carte", "Tour Eiffel", "📍 Tour Eiffel · Paris")
            "dis bonjour" -> effet("dis", "bonjour", "💬 bonjour")
            "partage coucou" -> effet("partage", "coucou", tr("Aperçu privé", "Private preview") + " · coucou")
            "sms Pixou coucou" -> effet("sms", "Pixou • coucou", tr("Brouillon", "Draft") + " · Pixou • coucou")
            else -> refus()
        }
    }

    fun texte(cle: String, fr: Boolean): String? {
        fun tr(f: String, a: String) = if (fr) f else a
        val sujet = cle.substringBeforeLast('.')
        if (cle.endsWith(".bravo")) return when {
            sujet.startsWith("arbre.telephone") -> tr("Bien joué ! Seul le téléphone imaginaire du jardin a changé.", "Well done! Only the garden’s imaginary phone changed.")
            sujet.startsWith("lec.reseau0.") || sujet.startsWith("hista.tour1.") ->
                tr("Bravo ! La Tour fonctionne entièrement hors ligne.", "Well done! The Tower works completely offline.")
            else -> null
        }
        if (!cle.endsWith(".dit") && cle != "arbre.telephone1.1.astuce") return null
        return when (sujet) {
            "lec.reseau0.0" -> tr("Compte les réponses aux trois échos simulés.", "Count the replies to three simulated pings.")
            "lec.reseau0.1" -> tr("Repère lo, la boucle locale fictive de la Tour.", "Find lo, the Tower’s simulated loopback interface.")
            "hista.tour1.0" -> tr("Lis le nom du poste fictif.", "Read the imaginary station’s name.")
            "hista.tour1.1", "arbre.telephone1.2" -> tr("Affiche une page fictive hors ligne.", "Display a simulated page offline.")
            "arbre.telephone0.0" -> tr("Dans le jardin, allume la lampe imaginaire.", "In the garden, switch on the imaginary lamp.")
            "lec.android0.3" -> tr("Éteins la lampe du jeu.", "Switch off the game lamp.")
            "arbre.telephone0.2" -> tr("Simule une vibration de 300 millisecondes.", "Simulate a 300 millisecond vibration.")
            "arbre.telephone0.3" -> tr("Lis la charge de la batterie fictive.", "Read the imaginary battery level.")
            "arbre.telephone1.0" -> tr("Liste les trois applications du jardin.", "List the three garden apps.")
            "arbre.telephone1.1" -> tr("Ouvre les paramètres fictifs du jardin.", "Open the garden’s simulated settings.")
            "lec.android1.1" -> tr("Place un repère sur le plan imaginaire de Paris.", "Place a marker on the imaginary map of Paris.")
            "arbre.telephone2.0" -> tr("Fais apparaître une bulle de dialogue.", "Show a speech bubble.")
            "arbre.telephone2.1" -> tr("Prévisualise un partage sans envoi.", "Preview a share without sending it.")
            "arbre.telephone2.2" -> tr("Prépare un brouillon pour Pixou. N’écris jamais de numéro.", "Draft a message for Pixou. Never enter a phone number.")
            else -> null
        }
    }
}

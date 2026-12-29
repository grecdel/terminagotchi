package fr.terminagotchi

/** Les cinq cartes du récit sont reconstruites dans la langue de la partie. */
object CartesSphinx {
    fun carnet(j: Jeu): String {
        val lu = j.extra.optJSONObject("crypte")?.optBoolean("cartesLues") == true
        return buildString {
            appendLine(t("cr.meuble.carnet"))
            if (lu) appendLine("[demasque] 5 (ok)")
            append(AccordSphinx.carnet(j))
            for ((nom, n) in solutions) if (j.extra.optJSONObject("crypte")?.optBoolean(nom)==true)
                appendLine("[$nom] $n (ok)")
        }
    }

    private fun carte(n: Int) = Crypte.messageCode(n, t("cr.msg.$n"))

    fun documents(j: Jeu): Map<String, String> = buildMap {
        put("crypte/regle_du_sphinx.txt", t("cr.meuble.regle", "nom" to j.nom))
        put("crypte/${Crypte.CARNET}", carnet(j))
        for (n in 1..5) put("crypte/messages/message_$n.txt", carte(n))
    }

    /** Aucune donnée saisie ne devient un argument du décodeur. */
    fun montrer(j: Jeu, ligne: String): String? = when (ligne) {
        "echo bonjour | base64" -> java.util.Base64.getEncoder().encodeToString("bonjour\n".toByteArray())
        "base64 -d messages/message_1.txt" ->
            String(java.util.Base64.getDecoder().decode(carte(1).trim()), Charsets.UTF_8)
        "xxd -r -p messages/message_2.txt" ->
            String(carte(2).trim().chunked(2).map { it.toInt(16).toByte() }.toByteArray(), Charsets.UTF_8)
        "crypte demasque" -> Crypte.lignesDemasque(j).joinToString("\n")
        else -> null
    }

    // Deux tableaux fixes. Seuls les choix réussis sont inscrits dans la partie.
    private val roue = listOf("▲", "●", "★", "◆")
    private val frise = listOf("★", "◆", "★", "●", "★")
    private val sceaux = listOf("▲ ● ★", "▲ ◆ ★", "▲ ● ★")
    private val solutions = mapOf("etoiles" to frise.count { it=="★" },
        "sceau" to sceaux.indexOfFirst { it != sceaux.first() } + 1)
    private fun tr(fr: String, en: String) = if (Langue.courante=="fr") fr else en
    private fun mouvement(depart: Int, pas: Int) =
        roue.joinToString(" ") + "\n" + roue[depart] + " → " + roue[(depart + pas + roue.size) % roue.size]
    private fun galerie() = sceaux.mapIndexed { i, dessin -> "${i+1}. $dessin" }.joinToString("\n")

    fun fresque(j: Jeu, action: String, ligne: String): String? {
        return when (action) {
            "crypte avance" -> mouvement(0,1)
            "crypte recule" -> mouvement(1,-1)
            "crypte demi" -> mouvement(0,roue.size/2)
            "crypte fresque" -> frise.joinToString(" ")
            "crypte empreinte 1" -> sceaux.first()
            "crypte empreinte 2" -> sceaux[1]
            "crypte compare" -> galerie()
            "crypte etoiles ?", "crypte sceau ?" -> {
                val nom = action.split(' ')[1]
                val n = solutions.getValue(nom)
                if (ligne != "crypte $nom $n") return null
                j.module("crypte").put(nom,true)
                "[$nom] $n (ok)"
            }
            else -> null
        }
    }

    fun reessayer(id: String) = if (id=="cr2")
        tr("Réessaie. Compte seulement les ★.", "Try again. Count only the ★ symbols.")+"\n"+frise.joinToString(" ")
    else tr("Réessaie. Compare le signe du milieu.", "Try again. Compare the middle symbol.")+"\n"+galerie()

    fun texte(cle: String): String? = when (cle) {
        "hist.cr2.titre" -> tr("La roue du Sphinx", "The Sphinx’s wheel")
        "hist.cr2.0.dit" -> tr("Avance d’un cran sur la roue à partir de ▲.", "Move one step forward on the wheel from ▲.")
        "hist.cr2.1.dit" -> tr("Depuis ●, recule d’un cran.", "From ●, move one step back.")
        "hist.cr2.2.dit" -> tr("Depuis ▲, fais un demi-tour.", "From ▲, turn halfway around.")
        "hist.cr2.3.dit" -> tr("Regarde la frise et compte les étoiles ★.", "Look at the frieze and count the stars ★.")
        "hist.cr2.4.dit" -> tr("Remplace ? par le nombre de ★. Relis crypte fresque.", "Replace ? with the number of ★. Read crypte fresque again.")
        "hist.cr2.0.bravo" -> tr("Après le triangle vient le disque.", "The disk follows the triangle.")
        "hist.cr2.1.bravo" -> tr("Le pas inverse te ramène au départ.", "The reverse step takes you back to the start.")
        "hist.cr2.2.bravo" -> tr("Deux crans sur quatre font un demi-tour.", "Two steps out of four make half a turn.")
        "hist.cr2.3.bravo" -> tr("Garde en tête le nombre d’étoiles.", "Remember the number of stars.")
        "hist.cr2.4.bravo" -> tr("Trois étoiles éclairent les sceaux.", "Three stars light up the seals.")
        "hist.cr3.titre" -> tr("Les empreintes du Sphinx", "The Sphinx’s prints")
        "hist.cr3.0.dit" -> tr("Observe la première empreinte dans la cire.", "Look at the first print in the wax.")
        "hist.cr3.1.dit" -> tr("Observe la deuxième empreinte.", "Look at the second print.")
        "hist.cr3.2.dit" -> tr("Compare les trois sceaux avec le premier.", "Compare all three seals with the first one.")
        "hist.cr3.3.dit" -> tr("Remplace ? par le numéro du sceau différent. Relis crypte compare.", "Replace ? with the odd seal’s number. Read crypte compare again.")
        "hist.cr3.0.bravo" -> tr("Le disque est au milieu.", "The disk is in the middle.")
        "hist.cr3.1.bravo" -> tr("Un seul signe a changé.", "Only one symbol changed.")
        "hist.cr3.2.bravo" -> tr("Cherche l’intrus parmi les trois.", "Find the odd one out.")
        "hist.cr3.3.bravo" -> tr("Le losange remplace le disque sur le deuxième sceau.", "The diamond replaces the disk on the second seal.")
        else -> if (cle.endsWith(".adulte")) tr("Dans le jeu, observe les formes et leur ordre.", "In the game, look at the shapes and their order.") else null
    }
}

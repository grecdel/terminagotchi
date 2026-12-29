package fr.terminagotchi

import java.io.File

/** Petits documents du profil. Les textes de recette ne sont jamais interprétés. */
object Recettes {
    const val SCRIPT = "atelier/miam.sh"
    const val FONCTION = "atelier/carnet.txt"
    const val CARTE = "jeu/carte.txt"
    const val CONFIG = "jeu/reglages.txt"
    private const val MESSAGE = "Miam !"
    private const val RECETTE = "echo \"$MESSAGE\"\n"
    private const val DEFINITION = "miam() { echo \"$MESSAGE\"; }\n"
    private const val PLAN = "#######\n#C....#\n#..#B.#\n#....X#\n#######\n"
    private const val VIE = "vie=3\n"
    private fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    private fun lire(j: Jeu, nom: String) = DocumentsJeu.sorties(j)[nom]
    fun recette(j: Jeu) = lire(j,SCRIPT) == RECETTE
    fun fonction(j: Jeu) = lire(j,FONCTION) == DEFINITION
    fun preparer(j: Jeu) {
        DocumentsJeu.ecrire(j,CARTE,PLAN)
        DocumentsJeu.ecrire(j,CONFIG,VIE)
    }
    fun restaurer(j: Jeu, id: String) {
        // Les anciennes parties peuvent avoir un acquis sans son document virtuel.
        if (id == "scripts1" || id == "scripts2") {
            if (!recette(j)) DocumentsJeu.ecrire(j,SCRIPT,RECETTE)
            if (id == "scripts2" && !fonction(j)) DocumentsJeu.ecrire(j,FONCTION,DEFINITION)
        }
        if (id == "createur1" || id == "createur2") {
            if (!planValide(lire(j,CARTE))) DocumentsJeu.ecrire(j,CARTE,PLAN)
            if (!vieValide(lire(j,CONFIG))) DocumentsJeu.ecrire(j,CONFIG,VIE)
        }
    }

    fun documents(j: Jeu): Map<String,String?> {
        val d = DocumentsJeu.sorties(j)
        return mapOf("atelier/plan_de_travail.txt" to Histoire.dire(j,"hist.meuble.plan"),
            SCRIPT to d[SCRIPT]?.takeIf { it == RECETTE }, FONCTION to d[FONCTION]?.takeIf { it == DEFINITION },
            CARTE to d[CARTE]?.takeIf(::planValide), CONFIG to d[CONFIG]?.takeIf(::vieValide))
    }

    // Numéros des cases du plan, en comptant les murs depuis zéro.
    private fun distance(plan: String): Int? {
        val grille = plan.replace("\n","")
        val file = ArrayDeque<Int>()
        val pas = mutableMapOf(8 to 0)
        file.add(8)
        while (file.isNotEmpty()) {
            val i = file.removeFirst()
            if (grille[i] == 'X') return pas[i]
            for (voisin in listOf(i-7,i+7,i-1,i+1)) {
                if (grille[voisin] == '#' || voisin in pas) continue
                pas[voisin] = pas.getValue(i)+1
                file.add(voisin)
            }
        }
        return null
    }
    fun planValide(s: String?): Boolean {
        if (s == null || s.length != PLAN.length) return false
        for (i in PLAN.indices) {
            val modifiable = PLAN[i] == '.' || i == 19
            if (if (modifiable) s[i] !in ".#" else s[i] != PLAN[i]) return false
        }
        return distance(s) != null
    }
    private fun vieValide(s: String?) = s != null && s.length == 6 && s[4] in '1'..'5' && s == "vie="+s[4]+"\n"
    fun pret(j: Jeu) = planValide(lire(j,CARTE)) && vieValide(lire(j,CONFIG))
    fun planChange(j: Jeu) = pret(j) && lire(j,CARTE) != PLAN
    fun vieChangee(j: Jeu) = pret(j) && lire(j,CONFIG) != VIE

    fun apercu(j: Jeu): String {
        val personnalise = pret(j)
        val plan = if (personnalise) lire(j,CARTE)!! else PLAN
        val vie = (if (personnalise) lire(j,CONFIG)!! else VIE)[4].digitToInt()
        return plan + "♥".repeat(vie) + " · " + tr("Pas jusqu’à X", "Steps to X") + " = " + distance(plan)
    }

    fun repondre(j: Jeu, ici: File, ligne: String): Commandes.Reponse {
        fun resultat(s: String, pause: Boolean = false) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur=Commandes.BLEU, sansTour=pause)
        fun aide() = resultat(tr("Ouvre + pour revoir la prochaine étape.", "Open + to review your next step."),true)
        val c = Histoire.leconCourante(j) ?: return aide()
        if (c.chap.id != "atelier" || j.niveau < c.niveau) return aide()
        val modele = c.etapes.getOrNull(j.etape)?.cmd ?: return aide()
        val piece = if (c.id.startsWith("createur") && c.id != "createur0") "jeu" else "atelier"
        if (ici != File(j.terrain,piece))
            return resultat(tr("Reviens avec ", "Go back with ")+"cd ~/terrain_terminagotchi/$piece",true)
        if (ligne != modele && !(modele.startsWith("edite ") && ligne.startsWith("$modele "))) return aide()
        val texte = when (modele) {
            "sh miam.sh" -> if (recette(j)) MESSAGE else return aide()
            "miam" -> if (fonction(j)) MESSAGE else return aide()
            "apercu" -> {
                if (c.id == "createur0") preparer(j)
                if (!pret(j)) return aide()
                apercu(j)
            }
            "edite carte.txt" -> {
                val plan = lire(j,CARTE)?.takeIf(::planValide) ?: return aide()
                fun conseil() = resultat(plan + tr(
                    "Change une case . ou # dans la grille intérieure (colonne 1–5, ligne 1–3). Garde un chemin de C à X. Exemple",
                    "Toggle a . or # in the inner grid (column 1–5, row 1–3). Keep a path from C to X. Example") +
                    "\nedite carte.txt 3 2",true)
                val xy = ligne.removePrefix("$modele ").split(' ')
                if (xy.size != 2 || xy[0].toIntOrNull() !in 1..5 || xy[1].toIntOrNull() !in 1..3) return conseil()
                val i = xy[1].toInt()*8 + xy[0].toInt()
                if (plan[i] !in ".#") return conseil()
                val modif = plan.replaceRange(i,i+1,if (plan[i]=='.') "#" else ".")
                if (!planValide(modif) || modif == PLAN) return conseil()
                DocumentsJeu.ecrire(j,CARTE,modif)
                modif
            }
            "edite reglages.txt" -> {
                if (!pret(j)) return aide()
                val valeur = ligne.removePrefix("$modele ")+"\n"
                if (!vieValide(valeur) || valeur == VIE || valeur == lire(j,CONFIG))
                    return resultat(lire(j,CONFIG) + tr("Choisis une autre vie de 1 à 5.", "Choose a different life value from 1 to 5.") +
                        "\nedite reglages.txt vie=4",true)
                DocumentsJeu.ecrire(j,CONFIG,valeur)
                valeur
            }
            else -> when (c.id to j.etape) {
                "scripts0" to 0 -> {
                    DocumentsJeu.ecrire(j,SCRIPT,RECETTE)
                    "miam.sh\n$RECETTE"
                }
                "scripts1" to 0 -> {
                    if (!recette(j)) return aide()
                    DocumentsJeu.ecrire(j,FONCTION,DEFINITION)
                    "~/.tgrc → carnet.txt\n$DEFINITION"
                }
                "scripts2" to 0 -> (1..3).joinToString("\n") { "Miam $it" }
                "scripts2" to 1 -> if (recette(j)) "oui" else "non"
                else -> return aide()
            }
        }
        return resultat(texte)
    }
}

package fr.terminagotchi

/** Les recettes fo1–fo3 sont des textes du scénario. Seule une recette intacte
 * produit son effet prédéfini dans la partie. Aucun interpréteur n'est utilisé. */
object ForgeSimulee {
    private const val MODULE = "forgeSimulee"
    private const val ENTETE = "#!/bin/sh\n"
    private const val MURS = ENTETE + "mkdir -p cabane\n"
    private const val CABANE = MURS + "touch cabane/porte.txt cabane/toit.txt\n"
    private const val SALUT = "echo \"Bonjour \$1 !\"\n"
    private const val COMPTE = SALUT + "echo \"Tu as donné \$# prénoms.\"\n"
    private const val QUESTION = "read prenom\necho \"Salut \$prenom !\"\n"
    private const val ABSENT = 2
    private val village = (1..10).map { "forge/village/cabane_$it" }

    private fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    private fun etat(j: Jeu) = j.extra.optJSONObject(MODULE)
    private fun script(j: Jeu, nom: String) = etat(j)?.optString(nom)?.takeIf { it.isNotEmpty() }
    fun cabaneOk(j: Jeu) = etat(j)?.optBoolean("cabane") == true
    fun villageOk(j: Jeu) = etat(j)?.optBoolean("village") == true
    fun carnet(j: Jeu) = etat(j)?.optString(Forge.CARNET)?.takeIf { it.isNotEmpty() }
        ?: (t("fo.meuble.carnet") + "\n")

    fun documents(j: Jeu): Map<String,String?> = mapOf(
        "forge/enclume.txt" to t("fo.meuble.enclume") + "\n",
        "forge/${Forge.CARNET}" to carnet(j),
        "forge/cabane.sh" to script(j,"cabane.sh"),
        "forge/salut.sh" to script(j,"salut.sh"),
        "forge/question.sh" to script(j,"question.sh"),
        "forge/cabane/porte.txt" to if (cabaneOk(j)) "" else null,
        "forge/cabane/toit.txt" to if (cabaneOk(j)) "" else null
    ) + mapOf(
        "forge/serpent.py" to if (etat(j)?.optBoolean("serpent") == true) Forge.serpentPy() else null,
        "forge/$JEU/devinette.sh" to if (etat(j)?.optBoolean("jeu") == true) Forge.devinetteSh() else null,
        "forge/donjon.sh" to script(j,"donjon.sh"),
        "forge/$TRESOR" to script(j,TRESOR),
        "forge/$JEU/.lieu" to nomJeu(j)?.let { "$it\n" },
        "forge/$PAGE" to script(j,PAGE),
        "forge/$STYLE" to script(j,STYLE)
    ) + ForgeMedia.documents(j)

    fun mode(j: Jeu, rel: String): String? = when {
        rel == "forge" || rel in dossiers(j) -> "drwxr-xr-x"
        documents(j)[rel] != null -> "-rw-r--r--"
        else -> null
    }

    private const val JEU = "mon_jeu"
    private const val TRESOR = "mon_jeu/donjon/salle_3/tresor.txt"
    private const val PAGE = "site/index.html"
    private const val STYLE = "site/style.css"
    private val salles = (1..3).map { "forge/mon_jeu/donjon/salle_$it" }
    fun donjon(j: Jeu) = etat(j)?.optBoolean("donjon") == true
    fun nomJeu(j: Jeu) = script(j,"nomJeu")?.takeIf { it == Forge.nomDuJeu(it) && donjon(j) }
    fun serveur(j: Jeu) = script(j,"serveur")
    private fun dossiers(j: Jeu) = buildList {
        if (cabaneOk(j)) add("forge/cabane")
        if (villageOk(j)) { add("forge/village"); addAll(village) }
        if (etat(j)?.optBoolean("jeu") == true) add("forge/$JEU")
        if (donjon(j)) { add("forge/$JEU/donjon"); addAll(salles) }
        if (etat(j)?.optBoolean("site") == true) add("forge/site")
        if (ForgeMedia.presente(j)) add("forge/multimedia")
    }

    // Même vue pour find et la carte. Aucune énumération du stockage.
    fun arbre(j: Jeu) = (dossiers(j) + documents(j).filterValues { it != null }.keys).sorted()

    // La seule source des redirections est le modèle fermé de la leçon.
    private fun texte(m: String) = m.substringAfter('\'').substringBeforeLast('\'') + "\n"

    private fun suite(j: Jeu, id: String, ligne: String): Commandes.Reponse {
        fun retour(s: String, pause: Boolean = false) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur = Commandes.BLEU, sansTour = pause)
        fun aide() = retour(tr("Relis la consigne avec +. Tu peux réessayer.", "Read the task with + and try again."),true)
        val etapes = Histoire.etapes(j,id)
        val modele = etapes.getOrNull(j.etape)?.cmd ?: return aide()
        if (!Commandes.modeleForge(ligne)) return aide()
        if (id == "fo7") return ForgeMedia.repondre(j,ligne)
        if (modele == "forge erreur ?") {
            if (ligne == modele || ligne == "forge erreur") return retour(t("fo.erreur.aide"),true)
            if (!ligne.startsWith("forge erreur ")) return aide()
            if (!ligne.substringAfterLast(' ').equals("IndexError",true))
                return retour(t("fo.indice.rep.erreur") + "\n" + t("fo.erreur.aide"),true)
            noter(j,"erreur","IndexError")
            return retour(t("fo.erreur.ok"))
        }
        if (modele.startsWith("forge carte ") && ligne.startsWith("forge carte ")) {
            if (!donjon(j) || script(j,TRESOR) == null) return aide()
            val nom = Forge.nomDuJeu(ligne.substringAfter('"').substringBefore('"'))
            if (nom.isEmpty()) return aide()
            j.module(MODULE).put("nomJeu",nom)
            noter(j,"carte",nom)
            return retour(tr("Sur la carte de la Forge", "On the Forge map") + " · 🎮 " + nom)
        }
        if (ligne != modele) return aide()
        fun enregistrer(cle: String, valeur: Any, message: String): Commandes.Reponse {
            j.module(MODULE).put(cle,valeur)
            return retour(message)
        }
        if (id == "fo6" && j.etape in 1..7) {
            if (etat(j)?.optBoolean("site") != true) return aide()
            val html = listOf(1,2,4).filter { it < j.etape }.joinToString("") { texte(etapes[it].cmd) }
            val css = if (j.etape > 3) texte(etapes[3].cmd) else ""
            if (script(j,PAGE).orEmpty() != html || script(j,STYLE).orEmpty() != css) return aide()
            if (j.etape in 1..4) {
                val cible = if (j.etape == 3) STYLE else PAGE
                val contenu = (if (" >> " in modele) html else "") + texte(modele)
                return enregistrer(cible,contenu,"✔ $cible\n$contenu")
            }
            if (modele == "forge serveur") {
                noter(j,"serveur","8642")
                return enregistrer("serveur","actif",tr("Lanterne allumée dans le jeu. Aucun réseau.",
                    "Game lantern on. No network."))
            }
            if (modele == "curl localhost:8642" && Forge.serveurOk(j)) return retour(html)
            return aide()
        }
        return when (modele) {
            "forge serpent" -> {
                val trace = Forge.donnees().optJSONArray("traceback") ?: return aide()
                val message = (0 until trace.length()).joinToString("\n") { trace.getString(it) }
                enregistrer("serpent",true,t("fo.serpent.titre") + "\n" + t("fo.tel.serpent") + "\n" + message)
            }
            "forge apercu" -> retour(Recettes.apercu(j))
            "forge jeu" -> {
                noter(j,"jeu","devinette")
                enregistrer("jeu",true,t("fo.jeu.titre") + "\nmon_jeu/devinette.sh")
            }
            "seq 1 10 | sh mon_jeu/devinette.sh" -> {
                if (etat(j)?.optBoolean("jeu") != true) return aide()
                // Horloge fictive stable à la reprise. La boucle s'arrête au bon nombre.
                val secret = 1 + (Histoire.graine(j).hashCode() and Int.MAX_VALUE) % 10
                val essais = (1..secret).joinToString("\n") {
                    "$it → " + if (it < secret) t("fo.devinette.plus") else t("fo.devinette.bravo","n" to it)
                }
                enregistrer("essais",secret,t("fo.devinette.debut") + "\n" + essais)
            }
            "sh donjon.sh" -> {
                if (script(j,"donjon.sh") != texte(etapes[3].cmd)) return aide()
                enregistrer("donjon",true,salles.joinToString("\n") { it.removePrefix("forge/") })
            }
            "find mon_jeu" -> retour(arbre(j).filter { it == "forge/$JEU" || it.startsWith("forge/$JEU/") }
                .joinToString("\n") { it.removePrefix("forge/") })
            "forge site" -> enregistrer("site",true,t("fo.site.texte"))
            "forge serveur stop" -> if (!Forge.serveurOk(j)) aide() else
                enregistrer("serveur","stop",tr("Lanterne éteinte.", "Lantern off."))
            "forge publier" -> if (!Forge.arreteOk(j)) aide() else retour(tr(
                "Un hébergeur rendrait la page publique. Demande conseil à un adulte avant de partager. Rien n’a été envoyé.",
                "A host could make your page public. Ask an adult before sharing. Nothing was sent."))
            else -> when {
                id == "fo5" && j.etape == 3 -> enregistrer("donjon.sh",texte(modele),"✔ donjon.sh")
                id == "fo5" && j.etape == 5 && donjon(j) ->
                    enregistrer(TRESOR,modele.substringAfter('"').substringBeforeLast('"') + "\n","✔ $TRESOR")
                else -> aide()
            }
        }
    }

    fun noter(j: Jeu, cle: String, valeur: String) {
        val avant = carnet(j).lineSequence().filter { !it.startsWith("[$cle]") && it.isNotBlank() }
        j.module(MODULE).put(Forge.CARNET, (avant + "[$cle] $valeur (ok)").joinToString("\n", postfix = "\n"))
    }

    fun repondre(j: Jeu, ligne: String): Commandes.Reponse {
        fun retour(s: String, pause: Boolean = false) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur = Commandes.BLEU, sansTour = pause)
        fun aide() = retour(tr("Ouvre + pour revoir la consigne.", "Open + to review your task."), true)
        val id = Histoire.leconId(j) ?: return aide()
        if (id in setOf("fo4","fo5","fo6","fo7")) return suite(j,id,ligne)
        if (id !in setOf("fo0","fo1","fo2","fo3")) return aide()
        val modele = Histoire.etapes(j,id).getOrNull(j.etape)?.cmd ?: return aide()
        if (modele == "forge code ?" || modele == "forge tours ?") {
            val cle = modele.split(' ')[1]
            val prefixe = "forge $cle"
            val nombre = ligne.removePrefix("$prefixe ")
            if (ligne != prefixe && ligne != modele &&
                (!ligne.startsWith("$prefixe ") || !nombre.matches(Regex("[0-9]{1,3}")))) return aide()
            val (a,z) = Forge.toursQuestion(Histoire.graine(j))
            val attendu = if (cle == "code") ABSENT else Forge.toursReponse(a,z)
            val question = t("fo.$cle.aide","a" to a,"z" to z)
            if (ligne == prefixe || ligne == modele) return retour(question,true)
            if (nombre != attendu.toString()) return retour(t("fo.indice.rep.$cle") + "\n" + question,true)
            noter(j,cle,nombre)
            return retour("✔ " + t("fo.$cle.ok","a" to a,"z" to z,"n" to attendu))
        }
        if (ligne != modele) return aide()
        fun ecrire(nom: String, avant: String?, contenu: String): Commandes.Reponse {
            if (script(j,nom) != avant)
                return retour(tr("La recette a changé. Vérifie ses lignes avec cat.",
                    "The recipe has changed. Check its lines with cat."), true)
            j.module(MODULE).put(nom,contenu)
            return retour("$nom\n" + contenu.trimEnd())
        }
        return when (id to j.etape) {
            "fo0" to 1 -> retour(documents(j).filterValues { it != null }.keys
                .map { it.removePrefix("forge/").substringBefore('/') }.distinct().sorted().joinToString("\n"))
            "fo0" to 2 -> retour(t("fo.meuble.enclume"))
            "fo1" to 0, "fo2" to 0, "fo3" to 0 -> {
                val cle = modele.substringAfter(' ')
                noter(j,cle,"lu")
                retour(t("fo.$cle.titre") + "\n" + t("fo.$cle.texte"))
            }
            "fo1" to 1 -> ecrire("cabane.sh",null,ENTETE)
            "fo1" to 2 -> ecrire("cabane.sh",ENTETE,MURS)
            "fo1" to 3 -> ecrire("cabane.sh",MURS,CABANE)
            "fo1" to 4 -> retour(script(j,"cabane.sh")?.trimEnd() ?: return aide())
            "fo1" to 5 -> {
                if (script(j,"cabane.sh") != CABANE) return aide()
                j.module(MODULE).put("cabane",true)
                retour("cabane/porte.txt\ncabane/toit.txt")
            }
            "fo2" to 1 -> retour("Bonjour " + modele.substringAfter('=').substringBefore(';'))
            "fo2" to 2 -> ecrire("salut.sh",null,SALUT)
            "fo2" to 3, "fo2" to 5 -> {
                val noms = modele.split(' ').drop(2)
                val compter = j.etape == 5
                if (script(j,"salut.sh") != (if (compter) COMPTE else SALUT)) return aide()
                retour("Bonjour ${noms.first()} !" + if (compter) "\nTu as donné ${noms.size} prénoms." else "")
            }
            "fo2" to 4 -> ecrire("salut.sh",SALUT,COMPTE)
            "fo2" to 6 -> ecrire("question.sh",null,QUESTION)
            "fo2" to 7 -> {
                if (script(j,"question.sh") != QUESTION) return aide()
                retour("Salut ${modele.substringAfter(' ').substringBefore(" |")} !")
            }
            "fo3" to 1 -> retour(tr("ls : fantome introuvable", "ls: fantome not found") + "\n$ABSENT")
            "fo3" to 3 -> if (documents(j)["forge/cabane/porte.txt"] != null) retour("La porte est là !") else aide()
            "fo3" to 4 -> retour((1..3).joinToString("\n") { "Tour $it" })
            "fo3" to 5 -> {
                j.module(MODULE).put("village",true)
                retour(village.joinToString("\n") { it.removePrefix("forge/") })
            }
            "fo3" to 6 -> if (villageOk(j)) retour(village.size.toString()) else aide()
            "fo3" to 7 -> retour((3 downTo 1).joinToString("\n"))
            else -> aide()
        }
    }
}

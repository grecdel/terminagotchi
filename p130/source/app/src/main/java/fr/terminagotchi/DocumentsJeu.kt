package fr.terminagotchi

import java.io.File

/** Les opérateurs portent sur des chaînes du scénario. Un chemin est une clé de partie. */
object DocumentsJeu {
    private const val MODULE = "documentsJeu"
    private const val COEUR = "coeur/coeur_repare.txt"
    private const val REPONSE = "coeur/reponse.txt"
    private val destination = Regex("""(?:coeur|citadelle|donnees)/[a-z0-9_]{1,48}[.](?:csv|txt)""")
    private val atelier = setOf(Recettes.SCRIPT,Recettes.FONCTION,Recettes.CARTE,Recettes.CONFIG)
    private val zones = setOf("crypte","coeur","citadelle","donnees","forge","robots","ondes","observatoire","temps","guilde","controle","machinerie","sommet")

    fun sorties(j: Jeu): Map<String,String> {
        val o = j.extra.optJSONObject(MODULE) ?: return emptyMap()
        return o.keys().asSequence().filter { destination.matches(it) || it in atelier }
            .associateWith { o.optString(it) }
    }

    fun ecrire(j: Jeu, rel: String, texte: String) {
        require((destination.matches(rel) || rel in atelier) && texte.length <= 32768)
        require(rel != COEUR || !protege(j))
        j.module(MODULE).put(rel, texte)
    }

    fun chercher(docs: Map<String,String?>, prefixe: String, suffixe: String): List<String> =
        docs.filter { (cle, valeur) ->
            val nom = cle.substringAfterLast('/')
            valeur != null && nom.startsWith(prefixe) && nom.endsWith(suffixe)
        }.keys.sorted()

    fun lignes(texte: String, mot: String) = texte.lineSequence().filter { mot in it }.toList()
    fun fichiersAvec(docs: Map<String,String>, mot: String) =
        docs.filterValues { lignes(it,mot).isNotEmpty() }.keys.sorted()

    fun protege(j: Jeu) = j.extra.optJSONObject(MODULE)?.optBoolean("protege") == true
    private fun assemblage(j: Jeu): String {
        val sources = Histoire.sourcesCoeur(j)
        return Histoire.FRAGMENTS.joinToString("\n", postfix="\n") { sources.getValue(it) }
    }

    fun repare(j: Jeu): Boolean {
        val o = j.extra.optJSONObject(MODULE) ?: return false
        val attendu = o.optString("assemblage")
        return attendu.isNotBlank() && o.optString(COEUR) == attendu
    }

    fun concerne(rel: String) = rel.startsWith("machines/") || rel in atelier || rel == "atelier/plan_de_travail.txt" || rel.substringBefore('/') in zones || rel in Histoire.FRAGMENTS || rel.endsWith("/griffure.txt")

    fun documents(j: Jeu): Map<String,String?> {
        val docs = mutableMapOf<String,String?>()
        if (Histoire.ouvert(j,"coeur")) {
            val sorties = sorties(j)
            docs.putAll(Histoire.sourcesCoeur(j))
            docs[COEUR] = sorties[COEUR]
            docs[REPONSE] = sorties[REPONSE]
        }
        if (Crypte.ouvert(j)) docs.putAll(CartesSphinx.documents(j))
        if (Histoire.ouvert(j,"citadelle")) docs.putAll(CitadelleSimulee.documents(j))
        if (Histoire.ouvert(j,"donnees")) docs.putAll(DonneesSimulees.documents(j))
        if (Histoire.ouvert(j,"guilde")) docs.putAll(Guilde.documents(j))
        if (Histoire.ouvert(j,"sommet")) docs.putAll(Sommet.documents(j))
        if (Histoire.ouvert(j,"machinerie")) docs.putAll(Machines.documents(j))
        if (Histoire.ouvert(j,"controle")) docs.putAll(Controle.documents(j))
        if (Histoire.ouvert(j,"temps")) docs.putAll(Temps.documents(j))
        if (Histoire.ouvert(j,"observatoire")) docs.putAll(Observatoire.documents(j))
        if (Histoire.ouvert(j,"ondes")) docs.putAll(OndesSimulees.documents(j))
        if (Histoire.ouvert(j,"robots")) docs.putAll(RobotsSimules.documents(j))
        if (Histoire.ouvert(j,"forge")) docs.putAll(ForgeSimulee.documents(j))
        if (Histoire.ouvert(j,"atelier")) docs.putAll(Recettes.documents(j))
        return docs
    }

    fun mode(j: Jeu, rel: String): String? = when {
        rel in Temps.rayons && Temps.rayonOuvert(j,rel) -> "drwx------"
        rel == COEUR && protege(j) -> "-r--r--r--"
        rel == "observatoire/secrets/.env" -> if (Observatoire.env600(j)) "-rw-------" else "-rw-r--r--"
        rel.startsWith("forge/") -> ForgeSimulee.mode(j,rel)
        rel.startsWith("citadelle/") -> CitadelleSimulee.mode(j,rel)
        else -> null
    }

    fun repondre(j: Jeu, ici: File, ligne: String): Commandes.Reponse {
        fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
        fun retour(s: String, pause: Boolean = false) = Commandes.Reponse("Simulation • Termina\n$s",
            couleur=Commandes.BLEU, sansTour=pause)
        fun aide(s: String) = retour(s,true)
        val suite = tr("Ouvre + pour revoir la consigne.", "Open + to review your task.")
        if (!Commandes.modeleDocument(ligne) && ligne!="ss -tln") return aide(suite)
        if (Commandes.modeleTour(ligne)) return TourSimulee.repondre(j, ici, ligne)
        val c = Histoire.leconCourante(j) ?: return aide(suite)
        if (c.chap.id !in zones || j.niveau < c.niveau) return aide(suite)
        val modele = c.etapes[j.etape].cmd
        if (c.id=="cit16") {
            if (ici != File(j.terrain, "citadelle"))
                return aide(tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi/citadelle")
            return VagueSimulee.repondre(j, ligne)
        }
        if (c.id in BoitesSimulees.lecons || Commandes.modeleBoite(ligne) != null) {
            val id = BoitesSimulees.lecons[c.id] ?: return aide(suite)
            if (ici != File(j.terrain, "citadelle"))
                return aide(tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi/citadelle")
            return BoitesSimulees.repondre(j, id, c, ligne)
        }
        if (c.id == "cit12" || Commandes.modeleLexique(ligne)) {
            if (c.id != "cit12" || !Commandes.modeleLexique(ligne)) return aide(suite)
            if (ici != File(j.terrain, "citadelle"))
                return aide(tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi/citadelle")
            val lecture = ligne != modele
            if (lecture && c.etapes.take(j.etape).none { it.cmd == ligne }) return aide(suite)
            return retour(CitadelleSimulee.lexique(j, ligne) ?: return aide(suite), lecture)
        }
        if (Commandes.modeleLettre(ligne) != null || c.id in setOf("cit10", "cit11")) {
            if (c.id !in setOf("cit10", "cit11")) return aide(suite)
            if (ici != File(j.terrain, "citadelle"))
                return aide(tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi/citadelle")
            return CitadelleSimulee.courrier(j, c, ligne)
        }
        if (c.chap.id == "crypte" || Commandes.modeleCarte(ligne)) {
            if (!Commandes.modeleCarte(ligne)) return aide(suite)
            if (ici != File(j.terrain,"crypte"))
                return aide(tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi/crypte")
            if (c.id in Commandes.accords && Commandes.modeleAccord(ligne))
                return AccordSphinx.repondre(j, c.id, ligne)
            if (c.id in Commandes.fresques) {
                val action = Commandes.modeleFresque(ligne) ?: return aide(suite)
                val i = Commandes.fresques.getValue(c.id).indexOf(action)
                if (i !in 0..j.etape) return aide(suite)
                val texte = CartesSphinx.fresque(j, action, ligne)
                    ?: return aide(CartesSphinx.reessayer(c.id))
                return retour(texte, i < j.etape)
            }
            if (c.id != "cr1") return aide(suite)
            val relire = ligne != modele
            if (relire && c.etapes.take(j.etape).none { it.cmd == ligne }) return aide(suite)
            val texte = CartesSphinx.montrer(j, ligne) ?: return aide(suite)
            return retour(texte, relire)
        }
        if (c.chap.id == "sommet" || Commandes.modeleSommet(ligne)) {
            if (c.chap.id != "sommet" || !Commandes.modeleSommet(ligne) || !Sommet.ouvert(j)) return aide(suite)
            if (ici != File(j.terrain,"sommet"))
                return aide(tr("Reviens avec ", "Go back with ")+"cd ~/terrain_terminagotchi/sommet")
            return SommetSimule.repondre(j,c.id,modele,ligne)
        }
        if (c.chap.id == "machinerie" || Commandes.modeleMachinerie(ligne)) {
            if (c.chap.id != "machinerie" || !Commandes.modeleMachinerie(ligne)) return aide(suite)
            val lieu = if (c.id == "sm9" && j.etape >= 7) "machines/ferme/loin" else "machines"
            if (ici != File(j.terrain,lieu))
                return aide(tr("Reviens avec ", "Go back with ")+"cd ~/terrain_terminagotchi/"+lieu)
            return SauvegardeSimulee.repondre(j,c.id,modele,ligne)
        }
        if (c.chap.id == "controle" || Commandes.modeleControle(ligne)) {
            if (c.chap.id != "controle" || !Commandes.modeleControle(ligne)) return aide(suite)
            if (ici != File(j.terrain,"controle"))
                return aide(tr("Reviens avec ", "Go back with ")+"cd ~/terrain_terminagotchi/controle")
            return ControleSimule.repondre(j,c.id,modele,ligne)
        }
        if (c.chap.id == "guilde" || Commandes.modeleGuilde(ligne)) {
            if (c.chap.id != "guilde" || !Commandes.modeleGuilde(ligne)) return aide(suite)
            val chemin = c.etapes[j.etape].ou
            val piece = File(j.terrain,"guilde")
            if (!ici.toPath().startsWith(piece.toPath()) || chemin != null && ici != File(j.terrain,chemin))
                return aide(tr("Reviens avec ", "Go back with ")+"cd ~/terrain_terminagotchi/"+(chemin ?: "guilde"))
            return GuildeSimulee.repondre(j,modele,ligne)
        }
        if (c.chap.id == "temps" || Commandes.modeleTemps(ligne)) {
            if (c.chap.id != "temps" || !Commandes.modeleTemps(ligne)) return aide(suite)
            val chemin = c.etapes[j.etape].ou
            val piece = File(j.terrain,"temps")
            if (!ici.toPath().startsWith(piece.toPath()) || chemin != null && ici != File(j.terrain,chemin))
                return aide(tr("Reviens avec ", "Go back with ")+"cd ~/terrain_terminagotchi/"+(chemin ?: "temps"))
            return Temps.simuler(j,chemin ?: "temps",modele,ligne)
        }
        if (c.chap.id == "observatoire" || Commandes.modeleObservation(ligne)) {
            if (c.chap.id != "observatoire" || !Commandes.modeleObservation(ligne)) return aide(suite)
            val chemin = c.etapes[j.etape].ou
            val piece = File(j.terrain,"observatoire")
            if (!ici.toPath().startsWith(piece.toPath()) || chemin != null && ici != File(j.terrain,chemin))
                return aide(tr("Reviens avec ", "Go back with ")+"cd ~/terrain_terminagotchi/"+(chemin ?: "observatoire"))
            return ObservatoireSimule.repondre(j,ici,ligne)
        }
        val lieu = when {
            c.id == "coeur1" && j.etape == 0 -> null
            c.id == "coeur1" || c.id == "coeur2" -> j.terrain
            else -> File(j.terrain,c.chap.piece)
        }
        if (lieu != null && lieu != ici) {
            val chemin = if (lieu == j.terrain) "" else "/" + c.chap.piece
            return aide(tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi$chemin")
        }
        if (c.chap.id == "ondes" || Commandes.modeleOndes(ligne)) {
            if (c.chap.id != "ondes" || !Commandes.modeleOndes(ligne)) return aide(suite)
            return OndesSimulees.repondre(j,ligne)
        }
        if (c.chap.id == "robots" || Commandes.modeleRobot(ligne)) {
            if (c.chap.id != "robots" || !Commandes.modeleRobot(ligne)) return aide(suite)
            return RobotsSimules.repondre(j,ici,ligne)
        }
        if (Commandes.modeleGarde(ligne) != null) {
            if (c.id !in setOf("cit6","cit7","cit8","cit9")) return aide(suite)
            return GardeSimulee.repondre(j,ligne)
        }
        if (c.chap.id == "forge" || Commandes.modeleForge(ligne)) {
            if (c.chap.id != "forge" || !Commandes.modeleForge(ligne)) return aide(suite)
            return ForgeSimulee.repondre(j,ligne)
        }
        val labo = Commandes.modeleLabo(ligne)
        if (labo != null) {
            if (c.chap.id != "donnees") return aide(suite)
            if (modele != labo) {
                val index = c.etapes.indexOfFirst { it.cmd == labo }
                if (c.id != "dn6" || index !in 1 until j.etape || !labo.startsWith("sqlite3 ")) return aide(suite)
                val rows = Donnees.lignesDuFichier(j) ?: return aide(suite)
                return DonneesTables.repondre(j,index,ligne,rows)
            }
            return DonneesSimulees.repondre(j,labo,ligne)
        }
        val relecture = c.etapes.take(j.etape).any { it.cmd == ligne } &&
            (ligne.startsWith("grep ") || ligne.startsWith("find ") || ligne.startsWith("wc ") ||
                ligne.startsWith("cut ") && ">" !in ligne)
        val reponse = '?' in modele && ligne.startsWith(modele.substringBefore('?')) &&
            ligne.endsWith(modele.substringAfter('?'))
        if (ligne != modele && !reponse && !relecture) return aide(suite)
        val action = if (relecture) ligne else modele
        if (c.chap.id == "donnees") return DonneesSimulees.repondre(j,action,ligne)
        if (c.chap.id == "citadelle") {
            if (reponse && ligne != "echo " + Citadelle.intrus() + " > intrus.txt")
                return aide(tr("Repère l’adresse avec le plus d’échecs. Remplace ? par cette adresse fictive.",
                    "Find the address with the most failures. Replace ? with that fictional address."))
            val r = CitadelleSimulee.repondre(j,action,ligne)
            return retour(r.texte,relecture || r.sansTour)
        }
        val sources = Histoire.sourcesCoeur(j)
        val texte = when (action.substringBefore(' ')) {
            "rev" -> sources.getValue("coeur/message_brouille.txt").lines().joinToString("\n") { Histoire.inverse(it) }
            "find" -> chercher(sources,"fragment","").joinToString("\n") { "~/terrain_terminagotchi/$it" } +
                "\n" + tr("Reviens avec ", "Go back with ") + "cd ~/terrain_terminagotchi"
            "cat" -> {
                if (protege(j)) return aide(suite)
                val texte = assemblage(j)
                ecrire(j,COEUR,texte)
                j.module(MODULE).put("assemblage",texte)
                "$COEUR\n$texte"
            }
            "chmod" -> {
                if (!repare(j)) return aide(suite)
                j.module(MODULE).put("protege",true)
                "-r--r--r--  $COEUR"
            }
            "grep" -> fichiersAvec(sources,"ABYSSOR").size.toString()
            "echo" -> {
                val n = ligne.substringAfter(' ').substringBefore(' ').toIntOrNull()
                if (n != Histoire.tracesAbyssor(j)) return aide(tr(
                    "Compte les fichiers, une seule fois chacun. Relis le résultat de grep et remplace ?.",
                    "Count each file once. Read the grep result again and replace ?."))
                ecrire(j,REPONSE,"$n\n")
                "$n → $REPONSE"
            }
            else -> return aide(suite)
        }
        return retour(texte,relecture)
    }
}

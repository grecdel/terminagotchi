package fr.terminagotchi

/** Laboratoire dn0 à dn6. Seules les captures fictives de donnees.json servent d'exemple. */
object DonneesSimulees {
    private const val SOURCE = "carnet_du_soigneur.txt"
    private const val COPIE = "carnet_corrige.txt"
    private const val LABO = "laboExemple"

    fun noter(j: Jeu, cle: String, contenu: String) {
        val carnet = Donnees.carnet(j).ifEmpty { t("dn.meuble.carnet") }
            .lines().filter { it.isNotBlank() && !it.startsWith("[$cle]") }
        DocumentsJeu.ecrire(j,"donnees/"+Donnees.CARNET,
            (carnet.takeLast(20) + "[$cle] $contenu (ok)").joinToString("\n",postfix="\n"))
    }

    fun enclos(j: Jeu): Set<String> {
        val liste = j.extra.optJSONObject(LABO)?.optJSONArray("enclos") ?: return emptySet()
        return (0 until liste.length()).map { liste.optString(it) }
            .filter { it.matches(Regex("[A-Za-z]{1,32}[.]txt")) }.toSet()
    }

    // Garder la langue du carnet au moment de la dictée, même après changement de langue.
    fun correction(j: Jeu, rows: List<Map<String,String>>): String? {
        val initial = j.extra.optJSONObject(LABO)?.optString("dictee") ?: return null
        val (_,_,faute,bon) = Donnees.carnetSoigneur(rows)
        if (faute.isEmpty() || faute !in initial || initial.length > 4096) return null
        return initial.replace(faute,bon)
    }

    private fun avance(j: Jeu, id: String, ligne: String, rows: List<Map<String,String>>,
                       table: List<String>, docs: Map<String,String?>): Commandes.Reponse {
        fun lire(nom: String) = docs["donnees/$nom"]
        fun ecrire(nom: String, contenu: String) = DocumentsJeu.ecrire(j,"donnees/$nom",contenu)
        fun retour(s: String, pause: Boolean = false, code: Int = 0) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur=Commandes.BLEU, sansTour=pause, code=code)
        fun aide() = retour(texte("Vérifie la consigne avec +.", "Check the task with +."),true)
        fun fichier(l: List<*>) = l.joinToString("\n",postfix="\n")
        val etape = j.etape
        if (!Donnees.assez(id,rows)) return aide()
        if (id == "dn6") return DonneesTables.repondre(j,etape,ligne,rows)
        if (id == "dn3") {
            val (dictee,_,faute,bon) = Donnees.carnetSoigneur(rows)
            if (etape == 0) {
                j.module(LABO).put("dictee",dictee)
                ecrire(SOURCE,dictee)
                noter(j,"copiste","$faute → $bon")
                return retour(t("dn.copiste.texte","faute" to faute,"bon" to bon))
            }
            val avant = lire(SOURCE) ?: return aide()
            val juste = correction(j,rows) ?: return aide()
            if (avant != j.extra.optJSONObject(LABO)?.optString("dictee")) return aide()
            if (etape in listOf(2,3,6) && ligne.substringAfter("s/").substringBeforeLast("/").split('/') != listOf(faute,bon))
                return retour(texte("Remplace les deux ? dans cet ordre", "Replace both ? marks in this order")+"\n$faute → $bon",true)
            val original = avant.trimEnd('\n').lines()
            if (etape >= 4 && lire(COPIE) != juste) return aide()
            return when (etape) {
                2 -> retour(original.joinToString("\n") { it.replaceFirst(faute,bon) })
                3 -> { ecrire(COPIE,juste); retour("$COPIE\n$juste") }
                4 -> {
                    val apres = juste.trimEnd('\n').lines()
                    val changements = original.indices.filter { original[it] != apres[it] }
                    if (changements.isEmpty()) return aide()
                    retour(changements.joinToString("\n") { i ->
                        "${i+1}c${i+1}\n< ${original[i]}\n---\n> ${apres[i]}"
                    },code=1)
                }
                5 -> retour(juste.lines().subList(1,4).joinToString("\n"))
                6 -> { ecrire(SOURCE,juste); retour("$SOURCE\n$juste") }
                else -> aide()
            }
        }
        val attaques = Donnees.attaques(rows).sorted()
        val moyenne = Donnees.moyenne(rows)
        val m = Donnees.nombreAwk(moyenne)
        if (id == "dn4") {
            if (etape >= 6 && !Donnees.attaquesOk(j)) return aide()
            return when (etape) {
                0 -> { noter(j,"calcul","awk"); retour(t("dn.calcul.texte")) }
                1 -> retour(table.take(5).joinToString("\n") { val c=it.split(','); c[0]+" "+c[3] })
                2 -> retour(Donnees.somme(rows).toString())
                3 -> retour(m)
                5 -> {
                    ecrire("attaques.txt",fichier(attaques))
                    retour(attaques.mapIndexed { i,n -> "${i+1}  $n" }.joinToString("\n"))
                }
                7 -> retour("${attaques.first()}\n${attaques.last()}")
                4,6,8 -> {
                    val cle = ligne.split(' ')[1]
                    val n = attaques.size
                    val juste = when (etape) {
                        4 -> moyenne
                        6 -> (attaques[(n-1)/2]+attaques[n/2])/2.0
                        else -> Donnees.etendue(rows).toDouble()
                    }
                    val rep = ligne.substringAfterLast(' ').replace(',','.').toDoubleOrNull()
                    if (rep != juste && !(etape==4 && rep==kotlin.math.floor(juste+0.5)))
                        return retour(if (etape==6) Histoire.dire(j,"hist.dn4.6.dit") else t("dn.indice.rep.$cle"),true)
                    val valeur = Donnees.nombreAwk(juste)
                    noter(j,cle,valeur)
                    retour(t("dn.$cle.ok","s" to Donnees.somme(rows),"n" to n,"m" to valeur,"moy" to m,
                        "max" to attaques.last(),"min" to attaques.first(),"e" to valeur))
                }
                else -> aide()
            }
        }
        if (id != "dn5") return aide()
        val noms = rows.map { it.getValue("nom") }.distinct().sorted()
        val podium = table.drop(1).sortedWith(compareByDescending<String> { it.split(',')[3].toInt() }
            .thenByDescending { it }).take(3)
        val debut = fichier(podium)
        val rapport = debut + "moyenne $m\n"
        return when (etape) {
            0 -> { noter(j,"chaine","tee"); retour(t("dn.chaine.texte")) }
            1 -> retour(table.filter { "eau" in it || "glace" in it }.joinToString("\n"))
            2 -> retour(noms.joinToString(" "))
            3 -> {
                val fichiers = noms.map { "$it.txt" }
                j.module(LABO).put("enclos",org.json.JSONArray(fichiers))
                retour(fichiers.joinToString("\n") { "enclos/$it" })
            }
            4 -> { ecrire("rapport.txt",debut); retour(debut) }
            5 -> {
                if (lire("rapport.txt") != debut) return aide()
                ecrire("rapport.txt",rapport)
                retour(rapport)
            }
            6 -> {
                if (lire("rapport.txt") != rapport || !Donnees.enclosOk(j)) return retour(t("dn.bilan.pas_encore"),true)
                val certificat = t("dn.bilan.texte","n" to rows.size,"especes" to noms.size,"top" to attaques.last(),
                    "m" to m,"shiny" to Donnees.nbShiny(rows))
                ecrire("certificat_du_savant.txt",certificat+"\n")
                noter(j,"bilan","rapport")
                retour(certificat)
            }
            else -> aide()
        }
    }

    private val fichiers = listOf(Donnees.CSV, Donnees.CARNET, "especes.txt", "forces.txt",
        SOURCE, COPIE, "attaques.txt", "rapport.txt", "certificat_du_savant.txt",
        "top3.txt", "colonnes.txt", "noms.txt", "types.txt")
    private fun texte(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    private fun exemple() = texte("Collection d’exemple. Tes captures restent inchangées.",
        "Sample collection. Your own captures stay unchanged.")

    fun documents(j: Jeu): Map<String, String?> {
        val sorties = DocumentsJeu.sorties(j)
        val docs = fichiers.associateBy({ "donnees/$it" }, { sorties["donnees/$it"] }).toMutableMap()
        val labo = t("dn.meuble.laboratoire")
        docs["donnees/laboratoire.txt"] = labo.substringBeforeLast("\n\n") + "\n\n" + exemple()
        docs["donnees/" + Donnees.CARNET] = docs["donnees/" + Donnees.CARNET] ?: t("dn.meuble.carnet")
        for (nom in enclos(j)) docs["donnees/enclos/$nom"] = ""
        docs.putAll(DonneesTables.documents(j))
        return docs
    }

    fun repondre(j: Jeu, modele: String, ligne: String): Commandes.Reponse {
        val lecon = Histoire.leconCourante(j)
        val actuel = lecon?.etapes?.getOrNull(j.etape)?.cmd
        val lecture = actuel != modele
        fun retour(s: String, pause: Boolean = lecture) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur = Commandes.BLEU, sansTour = pause)
        fun aide() = retour(texte("Ouvre + pour revoir la consigne.", "Open + to review your task."), true)
        if (lecon == null || lecon.id !in Donnees.IDS) return aide()
        val suite = lecon.id in setOf("dn3","dn4","dn5","dn6")
        if (suite && (lecture || Commandes.modeleLabo(ligne) != modele)) return aide()
        if (!suite && ligne != modele && !(modele.endsWith(" ?") && ligne.startsWith(modele.dropLast(1)) &&
            ligne.substringAfterLast(' ').matches(Regex("[0-9]{1,4}")) && ligne.count { it == ' ' } == 2)) return aide()
        val docs = documents(j)
        fun lire(nom: String) = docs["donnees/$nom"]
        fun ecrire(nom: String, contenu: String) = DocumentsJeu.ecrire(j,"donnees/$nom",contenu)
        fun liste(s: String) = s.trimEnd('\n').lines()
        fun fichier(l: List<String>) = l.joinToString("\n", postfix = "\n")

        if (modele == "collection --csv > collection.csv") {
            if (lecture || lire(Donnees.CSV) != null) return aide()
            val captures = Donnees.lignesCollection(Donnees.collectionTest())
            if (captures.size < Donnees.minimum("dn1")) return aide()
            ecrire(Donnees.CSV, Donnees.csvTexte(captures))
            return retour(exemple() + "\n" + t("dn.csv.ok","n" to captures.size))
        }
        val csv = lire(Donnees.CSV) ?: return retour(t("dn.indice.pas_de_csv"),true)
        val rows = Donnees.lireCsv(csv)
        if (rows.isEmpty()) return aide()
        val table = liste(csv)
        if (table.first() != Donnees.colonnes.joinToString(",") || table.size != rows.size + 1) return aide()
        if (suite) {
            // Les noms de documents et les valeurs ne peuvent provenir que du jeu.
            val exemple = Donnees.lignesCollection(Donnees.collectionTest())
            if (rows.size != exemple.size || table.drop(1).map { it.split(',').dropLast(1) } != exemple.map { it.dropLast(1) }) return aide()
            return avance(j,lecon.id,ligne,rows,table,docs)
        }
        fun colonne(i: Int) = table.map { it.substringBefore('\r').split(',')[i-1] }
        val sortie = when (modele) {
            "head -3 collection.csv" -> table.take(3).joinToString("\n")
            "wc -l collection.csv" -> "${csv.count { it == '\n' }} collection.csv"
            "donnees combien ?", "donnees shiny ?" -> {
                if (lecture) return aide()
                val cle = modele.split(' ')[1]
                val n = if (cle == "combien") rows.size else Donnees.nbShiny(rows)
                if (ligne.substringAfterLast(' ').toIntOrNull() != n) return retour(t("dn.indice.rep.$cle"),true)
                noter(j,cle,n.toString())
                "✔ " + t("dn.$cle.ok", "n" to n, "l" to rows.size + 1, "total" to rows.size, "pc" to n * 100 / rows.size)
            }
            "donnees trier" -> {
                if (lecture) return aide()
                ecrire("especes.txt", Donnees.especesTxt(rows))
                ecrire("forces.txt", Donnees.forcesTxt(rows))
                t("dn.trier.titre") + "\n" + t("dn.trier.texte")
            }
            "sort especes.txt | uniq -c | sort -rn | head -3" ->
                Donnees.effectifs(liste(lire("especes.txt") ?: return aide()))
                    .sortedWith(compareByDescending<Pair<String,Int>> { it.second }.thenByDescending { it.first })
                    .take(3).joinToString("\n") { (nom,n) -> "$n $nom" }
            "sort -nr forces.txt | head -3 > top3.txt" -> {
                if (lecture) return aide()
                val forces = liste(lire("forces.txt") ?: return aide())
                if (forces.size < 3 || forces.any { it.substringBefore(' ').toIntOrNull() == null }) return aide()
                val top = forces.sortedWith(compareByDescending<String> { it.substringBefore(' ').toInt() }
                    .thenByDescending { it }).take(3)
                ecrire("top3.txt", fichier(top))
                "✓ top3.txt\n" + top.joinToString("\n")
            }
            "donnees colonnes" -> {
                if (lecture) return aide()
                val def = Donnees.colonnes.mapIndexed { i, c -> "${i+1}  $c  " + t("dn.col.$c") }
                ecrire("colonnes.txt", fichier(def))
                t("dn.colonnes.titre") + "\n" + def.joinToString("\n")
            }
            "head -1 collection.csv | tr ',' '\\n'" -> table.first().replace(',', '\n')
            "cut -d, -f2 collection.csv | tail -n +2 | sort | uniq -c" ->
                Donnees.effectifs(colonne(2).drop(1)).sortedBy { it.first }.joinToString("\n") { (type,n) -> "$n $type" }
            "cut -d, -f10 collection.csv | grep -c 1" ->
                DocumentsJeu.lignes(fichier(colonne(10)), "1").size.toString()
            "cut -d, -f1 collection.csv > noms.txt && cut -d, -f2 collection.csv > types.txt" -> {
                if (lecture) return aide()
                ecrire("noms.txt", fichier(colonne(1)))
                ecrire("types.txt", fichier(colonne(2)))
                "✓ noms.txt\n✓ types.txt"
            }
            "paste -d: noms.txt types.txt | head -5" -> {
                val noms = liste(lire("noms.txt") ?: return aide())
                val types = liste(lire("types.txt") ?: return aide())
                noms.zip(types).take(5).joinToString("\n") { (nom,type) -> "$nom:$type" }
            }
            else -> return aide()
        }
        return retour(sortie)
    }
}

package fr.terminagotchi

/** dn6. Les requêtes du catalogue décrivent des opérations sur deux listes en mémoire.
 * La partie conserve leur contenu lisible. Aucun texte saisi ne sert de requête. */
object DonneesTables {
    private const val MODULE = "tablesSimulees"
    private const val BASE = "donnees/collection.db"
    private val reponse = Regex("donnees sql ([A-Za-z_]{1,32})")

    private fun texte(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    private fun copie(j: Jeu) = j.extra.optJSONObject(MODULE)?.optString(BASE)?.takeIf { it.isNotBlank() }

    fun documents(j: Jeu): Map<String,String?> = mapOf(BASE to copie(j))

    private class Tables(val rows: List<Map<String,String>>) {
        // Une ligne par espèce, mais deux captures du même nom restent deux lignes dans creatures.
        val especes = rows.map { it.getValue("nom") }.distinct().mapNotNull { nom ->
            Bestiaire.espece(nom)?.takeIf { it.nom == nom }
        }.associateBy { it.nom }

        fun rendu(): String = buildString {
            val colonnes = Donnees.colonnes
            append("[creatures]\n").append(colonnes.joinToString("|")).append('\n')
            for (r in rows) append(colonnes.joinToString("|") { r.getValue(it) }).append('\n')
            append("[especes]\nnom|numero|habitat|puissance\n")
            for (e in especes.values)
                append("${e.nom}|${e.numero}|${Donnees.asciiId(e.habitat)}|${e.puissance}\n")
        }
    }

    private fun tables(rows: List<Map<String,String>>): Tables? {
        val colonnes = Donnees.colonnes
        if (rows.isEmpty() || !Donnees.assez("dn6", rows) || colonnes.isEmpty()) return null
        if (rows.any { r -> r["attaque"]?.trim()?.toIntOrNull() !in 0..9999 ||
                colonnes.any { c -> r[c] == null } }) return null
        return Tables(rows)
    }

    fun prete(j: Jeu): Boolean {
        val base = copie(j) ?: return false
        val csv = DocumentsJeu.sorties(j)["donnees/${Donnees.CSV}"] ?: return false
        return base == tables(Donnees.lireCsv(csv))?.rendu() && Donnees.dansCarnet(j, "base")
    }

    fun repondre(j: Jeu, index: Int, ligne: String, rows: List<Map<String,String>>): Commandes.Reponse {
        val lecture = index != j.etape
        fun retour(s: String, pause: Boolean = lecture) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur = Commandes.BLEU, sansTour = pause)
        fun aide() = retour(texte("Ouvre + pour revoir la consigne.", "Open + to review your task."), true)
        if (Histoire.leconId(j) != "dn6" || index !in 0..8 || index > j.etape) return aide()
        val modele = Histoire.etapes(j, "dn6").getOrNull(index)?.cmd ?: return aide()
        val mot = reponse.matchEntire(ligne)?.groupValues?.get(1)
        if (ligne != modele && !(index == 6 && mot != null)) return aide()
        if (lecture && (index == 0 || index == 6)) return aide()
        val tables = tables(rows) ?: return retour(t("dn.indice.pas_de_csv"), true)
        val contenu = tables.rendu()
        if (index != 0 && (copie(j) != contenu || !Donnees.dansCarnet(j, "base")))
            return retour(texte("La base ne correspond plus à la collection. Reprends la leçon.",
                "The tables no longer match the collection. Restart the lesson."), true)
        val sortie = when (index) {
            0 -> {
                j.module(MODULE).put(BASE, contenu)
                DonneesSimulees.noter(j, "base", rows.size.toString())
                t("dn.base.titre") + "\ncollection.db\ncreatures • ${rows.size}\nespeces • ${tables.especes.size}"
            }
            1 -> "creatures  especes"
            2 -> Donnees.donnees().optJSONObject("schema")?.optString("creatures")
                ?.takeIf { it.isNotBlank() }?.let { it.removeSuffix(";") + ";" } ?: return aide()
            3 -> rows.sortedByDescending { it.getValue("attaque").trim().toInt() }.take(3)
                .joinToString("\n") { "${it["nom"]}|${it["attaque"]}" }
            4 -> rows.filter { it["type"] == "eau" }.joinToString("\n") { "${it["nom"]}|${it["variante"]}" }
            5 -> Donnees.effectifs(rows.map { it.getValue("type") }).joinToString("\n") { (type,n) -> "$type|$n" }
            6 -> {
                val type = Donnees.asciiId(mot)
                if (mot == null || type !in Donnees.typesMajoritaires(rows))
                    return retour(t("dn.indice.rep.sql") + "\n" + texte(
                        "En cas d’égalité, choisis l’un des types en tête.",
                        "If several types tie for first place, choose any of them."), true)
                DonneesSimulees.noter(j, "sql", type)
                "✔ " + t("dn.sql.ok", "type" to type, "n" to rows.count { it["type"] == type }, "total" to rows.size)
            }
            7 -> rows.mapNotNull { r -> tables.especes[r.getValue("nom")] }.take(5)
                .joinToString("\n") { "${it.nom}|${Donnees.asciiId(it.habitat)}" }
            8 -> Donnees.moyenne(rows).toString()
            else -> return aide()
        }
        return retour(sortie)
    }
}

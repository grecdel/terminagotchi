package fr.terminagotchi

/** fo7. L'unique source est le JPEG fictif du jeu. La sauvegarde ne contient
 * ni image ni chemin fourni par le joueur, seulement l'étape et le certificat. */
object ForgeMedia {
    private const val MODULE = "forgeMedia"
    private const val FICHIER = "photo_exemple.jpg"
    private const val PHOTO = "forge/multimedia/$FICHIER"
    private const val CERTIFICAT = "forge/certificat_de_la_forge.txt"
    private val appareil = Regex("forge appareil ([A-Za-z]{1,32})")
    private fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    private fun etat(j: Jeu) = j.extra.optJSONObject(MODULE)
    private fun certificat(j: Jeu) = etat(j)?.optString("certificat")?.takeIf { it.isNotBlank() }

    fun presente(j: Jeu) = etat(j)?.optString("photo") in setOf("exemple","propre")
    fun documents(j: Jeu): Map<String,String?> = mapOf(
        PHOTO to if (presente(j)) "[JPEG]" else null,
        CERTIFICAT to certificat(j)
    )

    private fun exemple(): ByteArray? {
        val jpeg = try { Forge.photoOctets() } catch (_: IllegalArgumentException) { return null }
        return jpeg.takeIf { Forge.aExif(it) }
    }

    // Chaque lecture fournit une copie indépendante. Le nettoyage est reproductible après reprise.
    fun photo(j: Jeu): ByteArray? = when (etat(j)?.optString("photo")) {
        "exemple" -> exemple()
        "propre" -> exemple()?.let { Forge.sansExif(it) }
        else -> null
    }

    private fun sansMetadonnees(jpeg: ByteArray) = !Forge.aExif(jpeg) && Forge.exifDe(jpeg)?.isEmpty() == true
    fun propre(j: Jeu): Boolean = photo(j)?.let { sansMetadonnees(it) } == true

    fun repondre(j: Jeu, ligne: String): Commandes.Reponse {
        fun retour(s: String, pause: Boolean = false) =
            Commandes.Reponse("Simulation • Termina\n$s", couleur = Commandes.BLEU, sansTour = pause)
        fun aide() = retour(tr("Ouvre + pour revoir la consigne.", "Open + to review your task."), true)
        if (Histoire.leconId(j) != "fo7") return aide()
        val modele = Histoire.etapes(j,"fo7").getOrNull(j.etape)?.cmd ?: return aide()
        if (ligne != modele && modele != "forge appareil ?") return aide()
        if (modele == "forge multimedia") {
            if (exemple() == null) return retour(t("fo.exif.pas_jpeg","fichier" to FICHIER),true)
            if (photo(j) != null) return aide()
            j.module(MODULE).put("photo","exemple")
            ForgeSimulee.noter(j,"multimedia","photo")
            return retour(t("fo.multimedia.titre") + "\nmultimedia/$FICHIER\n" +
                tr("Cette photo du jeu contient des informations inventées. Tes photos restent privées.",
                   "This game photo contains made-up details. Your photos stay private."))
        }
        val jpeg = photo(j) ?: return retour(t("fo.exif.introuvable","fichier" to FICHIER),true)
        return when (modele) {
            "ls multimedia" -> retour(FICHIER)
            "forge exif multimedia/$FICHIER" -> {
                val champs = Forge.exifDe(jpeg) ?: return aide()
                if (champs.isEmpty()) return retour(t("fo.exif.aucune"),true)
                val details = champs.joinToString("\n") { (cle,valeur) -> t("fo.exif.$cle") + "  " + valeur }
                ForgeSimulee.noter(j,"exif","$FICHIER ${champs.size}")
                retour(t("fo.exif.titre","fichier" to FICHIER) + "\n" + details + "\n" + t("fo.exif.morale"))
            }
            "forge appareil ?" -> {
                if (ligne == modele || ligne == "forge appareil") return retour(t("fo.appareil.aide"),true)
                val mot = appareil.matchEntire(ligne)?.groupValues?.get(1) ?: return aide()
                val marque = Forge.exifDe(jpeg)?.firstOrNull { it.first == "marque" }?.second ?: return aide()
                if (!mot.equals(marque,ignoreCase = true)) return retour(t("fo.indice.rep.appareil"),true)
                ForgeSimulee.noter(j,"appareil",marque)
                retour("✔ " + t("fo.appareil.ok","marque" to marque))
            }
            "forge nettoie multimedia/$FICHIER" -> {
                if (!Forge.aExif(jpeg)) return retour(t("fo.nettoie.deja","fichier" to FICHIER),true)
                val nettoye = Forge.sansExif(jpeg)
                if (!sansMetadonnees(nettoye)) return aide()
                j.module(MODULE).put("photo","propre")
                ForgeSimulee.noter(j,"nettoie",FICHIER)
                retour(t("fo.nettoie.ok","fichier" to FICHIER))
            }
            "forge bilan" -> {
                val manques = Forge.manquesBilan(j)
                if (manques.isNotEmpty()) return retour(t("fo.bilan.pas_encore") + "\n" +
                    manques.joinToString("\n") { "· " + t(it) }, true)
                val jeu = ForgeSimulee.nomJeu(j) ?: return aide()
                val titre = Forge.titreDuSite(j) ?: return aide()
                val texte = t("fo.bilan.texte","nom" to j.nom.ifEmpty { "?" },"jeu" to jeu,"titre" to titre)
                    .replace("servi sur 127.0.0.1","simulé dans le jeu")
                    .replace("served on 127.0.0.1","simulated in the game")
                j.module(MODULE).put("certificat",texte + "\n")
                ForgeSimulee.noter(j,"bilan","certificat")
                retour(t("fo.bilan.titre") + "\n" + texte)
            }
            else -> aide()
        }
    }
}

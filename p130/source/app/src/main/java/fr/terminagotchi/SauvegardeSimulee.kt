package fr.terminagotchi

import java.io.ByteArrayOutputStream
import java.security.MessageDigest
import java.util.zip.GZIPOutputStream
import java.util.zip.GZIPInputStream

/** Trois emplacements fixes dans le JSON de partie. Les noms tapés ne sont jamais résolus. */
object SauvegardeSimulee {
    private const val MODULE = "sauvegardeMachines"
    private const val DISQUE = "ferme/disque_2"
    private const val LOIN = "ferme/loin"
    private const val TAR = "sauvegarde.tar.gz"
    private const val NOTE = "sauvegarde.sha256"
    private const val SOURCE = "collection.txt"
    private val lieux = listOf("", DISQUE, LOIN)
    private fun cle(rel: String, nom: String) = if (rel.isEmpty()) nom else "$rel/$nom"
    private fun lire(j: Jeu, cle: String) = j.extra.optJSONObject(MODULE)?.optString(cle).orEmpty()

    // USTAR à un seul membre fixe. Le bourrage et la somme de l'en-tête font partie du cours.
    private fun tar(texte: String): ByteArray {
        val corps = texte.toByteArray()
        val bloc = ByteArray(512)
        fun champ(i: Int, s: String) { s.toByteArray().copyInto(bloc,i) }
        champ(0,SOURCE)
        champ(100,"0000600")
        champ(108,"0000000")
        champ(116,"0000000")
        champ(124,corps.size.toString(8).padStart(11,'0'))
        champ(136,"00000000000")
        champ(148,"        0")
        champ(257,"ustar")
        champ(263,"00")
        champ(148,bloc.sumOf { it.toInt() }.toString(8).padStart(6,'0') + "\u0000 ")
        return bloc + corps + ByteArray((512-corps.size%512)%512 + 1024)
    }

    // Latin-1 transporte chaque octet à l'identique dans une chaîne JSON, y compris après reprise.
    private fun emballer(texte: String): String {
        val sortie = ByteArrayOutputStream()
        GZIPOutputStream(sortie).use { it.write(tar(texte)) }
        return sortie.toByteArray().toString(Charsets.ISO_8859_1)
    }

    fun archive(j: Jeu, rel: String): ByteArray? {
        if (rel !in lieux) return null
        val s = lire(j,cle(rel,TAR))
        return s.takeIf { it.length in 1..100000 }?.toByteArray(Charsets.ISO_8859_1)
    }

    private fun note(octets: ByteArray) = MessageDigest.getInstance("SHA-256").digest(octets)
        .joinToString("") { "%02x".format(it) } + "  $TAR\n"

    // Aucun extracteur général. Seule la collection d'origine peut être restaurée.
    private fun contenu(j: Jeu, rel: String): String? {
        val octets = archive(j,rel) ?: return null
        val taille = j.extra.optJSONObject(MODULE)?.optInt("taille") ?: return null
        if (taille !in 1..65536) return null
        val tampon = ByteArray(512 + ((taille+511)/512)*512 + 1024)
        try {
            GZIPInputStream(octets.inputStream()).use { flux ->
                var p = 0
                while (p < tampon.size) {
                    val lu = flux.read(tampon,p,tampon.size-p)
                    if (lu <= 0) return null
                    p += lu
                }
                if (flux.read() != -1) return null
            }
        } catch (_: java.io.IOException) { return null }
        val texte = String(tampon,512,taille,Charsets.UTF_8)
        return texte.takeIf { it.startsWith(Machines.MARQUE) && tar(it).contentEquals(tampon) }
    }

    fun archiveOk(j: Jeu) = contenu(j,"")?.let { it == lire(j,SOURCE) } == true
    fun copieValide(j: Jeu, rel: String): Boolean {
        val octets = archive(j,rel) ?: return false
        val empreinte = note(octets)
        return empreinte == lire(j,cle(rel,NOTE)) && empreinte == lire(j,"origine") && contenu(j,rel) != null
    }

    fun documents(j: Jeu): Map<String,String> {
        val docs = mutableMapOf("machines/$SOURCE" to lire(j,SOURCE).ifEmpty { Machines.collectionTexte(j) })
        for (rel in lieux) for (nom in listOf(TAR,NOTE)) {
            val k = cle(rel,nom)
            val v = lire(j,k)
            if (v.isNotEmpty()) docs["machines/$k"] = if (nom == TAR) "" else v
        }
        return docs
    }

    private fun prete(j: Jeu) = archiveOk(j) && lieux.all { copieValide(j,it) }
    fun panne(j: Jeu): Boolean {
        if (!prete(j)) return false
        val o = j.module(MODULE)
        o.put(SOURCE,t("ma.panne.cendres")+"\n")
        o.remove(TAR)
        o.remove(cle(DISQUE,TAR))
        o.remove("verifiee")
        return true
    }

    fun restauree(j: Jeu) = Machines.dansCarnet(j,"panne") && copieValide(j,LOIN) &&
        lire(j,"verifiee") == lire(j,"origine") && lire(j,SOURCE) == contenu(j,LOIN)

    fun repondre(j: Jeu, id: String, modele: String, ligne: String): Commandes.Reponse {
        fun tr(fr: String,en: String) = if (Langue.courante == "fr") fr else en
        fun retour(s: String,pause: Boolean = false) = Commandes.Reponse("Simulation • Termina\n$s",
            couleur=Commandes.BLEU,sansTour=pause)
        fun aide(s: String) = retour(s,true)
        val suite = tr("Revois la consigne avec +.", "Review your task with +.")
        val erreur = tr("Vérifie les copies et leurs empreintes. La collection reste en place.",
            "Check the copies and their checksums. The collection stays in place.")
        if (id !in setOf("sm7","sm8","sm9","sm10") || !Commandes.modeleMachinerie(ligne)) return aide(suite)
        if (modele == "machines monte ? ? ? ? ? ?" && ligne.startsWith("machines monte")) {
            val besoin = Machines.besoinEpreuve(Histoire.graine(j))
            if ('?' in ligne || ligne == "machines monte") return aide(Machines.lignesCatalogue(besoin).joinToString("\n"))
            val choix = ligne.split(' ').drop(2)
            val pb = Machines.montage(choix,besoin).problemes
            return retour(Machines.lignesMonte(j,choix).joinToString("\n"),pb.isNotEmpty())
        }
        if (modele == "machines drapeau ?" && ligne.startsWith("machines drapeau ")) {
            val arg = ligne.substringAfterLast(' ').takeUnless { it == "?" }
            val ok = Machines.dansCarnet(j,"demarre") && arg == Machines.drapeau(Histoire.graine(j))
            return retour(Machines.lignesDrapeau(j,arg).joinToString("\n"),!ok)
        }
        if (ligne != modele || '?' in ligne) return aide(suite)
        when (ligne) {
            "du -sh ." -> {
                val taille = 1048576 + Machines.documents(j).values.sumOf { it.toByteArray().size } +
                    lieux.sumOf { archive(j,it)?.size ?: 0 }
                return retour("%.1fM\t.".format(java.util.Locale.ROOT,taille/1048576.0))
            }
            "tar czf $TAR $SOURCE" -> {
                val texte = Machines.collectionTexte(j)
                val taille = texte.toByteArray().size
                if (taille !in 1..65536) return aide(erreur)
                val o = j.module(MODULE)
                o.put(SOURCE,texte).put("taille",taille).put(TAR,emballer(texte))
                o.remove("verifiee")
                o.remove("origine")
                for (rel in lieux) {
                    o.remove(cle(rel,NOTE))
                    if (rel.isNotEmpty()) o.remove(cle(rel,TAR))
                }
            }
            "sha256sum $TAR > $NOTE" -> {
                if (!archiveOk(j)) return aide(erreur)
                val empreinte = note(archive(j,"")!!)
                j.module(MODULE).put(NOTE,empreinte).put("origine",empreinte)
            }
            "cp $TAR $NOTE $DISQUE/", "cp $TAR $NOTE $LOIN/" -> {
                if (!copieValide(j,"")) return aide(erreur)
                val rel = if (ligne.endsWith("$DISQUE/")) DISQUE else LOIN
                for (nom in listOf(TAR,NOTE)) j.module(MODULE).put(cle(rel,nom),lire(j,nom))
            }
            "machines panne" -> {
                if (!prete(j)) return aide(erreur)
                return retour(Machines.lignesPanne(j).joinToString("\n"))
            }
            "sha256sum -c $NOTE" -> {
                if (!copieValide(j,LOIN)) return aide(erreur)
                j.module(MODULE).put("verifiee",lire(j,"origine"))
                return retour("$TAR: OK")
            }
            "tar xzf $TAR -C ../.." -> {
                if (!Machines.dansCarnet(j,"panne") || !copieValide(j,LOIN) ||
                    lire(j,"verifiee") != lire(j,"origine")) return aide(erreur)
                j.module(MODULE).put(SOURCE,contenu(j,LOIN) ?: return aide(erreur))
            }
            "machines demarre" -> {
                val avant = Machines.etat(j).optInt("demarrages")
                val s = Machines.lignesDemarre(j).joinToString("\n")
                return retour(s, Machines.etat(j).optInt("demarrages") == avant)
            }
            else -> return retour(Machines.commande(j,ligne.substringAfter(' ')))
        }
        return retour(tr("Terminé dans la ferme fictive.", "Done in the simulated farm."))
    }
}

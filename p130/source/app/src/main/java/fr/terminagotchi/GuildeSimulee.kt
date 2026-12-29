package fr.terminagotchi

import java.security.MessageDigest

/** Les textes et octets viennent du scénario. Les modèles ne sont jamais évalués. */
object GuildeSimulee {
    private fun tr(fr:String,en:String) = if (Langue.courante=="fr") fr else en
    private fun sha(octets:ByteArray) = MessageDigest.getInstance("SHA-256").digest(octets)
        .joinToString("") { "%02x".format(java.util.Locale.ROOT,it) }

    private fun arbre(docs:Map<String,String>):String {
        val dossiers = sortedMapOf<String,MutableSet<String>>()
        for (nom in docs.keys.filter { it.startsWith("code_du_jeu/") }) {
            var chemin = nom
            while ('/' in chemin) {
                val parent = chemin.substringBeforeLast('/')
                dossiers.getOrPut(parent) { sortedSetOf() }.add(chemin.substringAfterLast('/'))
                chemin = parent
            }
        }
        return dossiers.entries.joinToString("\n\n") { (nom,fils) -> nom+":\n"+fils.joinToString("\n") }
    }

    private fun chercher(docs:Map<String,String>, noms:Boolean):String {
        val texte = if (noms) "faim" else "def etat_de"
        return docs.toSortedMap().flatMap { (nom,source) ->
            if (!nom.startsWith("code_du_jeu/pc/tg/") || texte !in source) emptyList()
            else if (noms) listOf(nom)
            else source.lines().mapIndexedNotNull { i,s -> if (texte in s) "$nom:"+(i+1)+":$s" else null }
        }.joinToString("\n")
    }

    fun repondre(j:Jeu, modele:String, ligne:String):Commandes.Reponse {
        fun retour(s:String, pause:Boolean=false, code:Int=0) = Commandes.Reponse(
            "Simulation • Termina\n$s",couleur=Commandes.BLEU,sansTour=pause,code=code)
        fun aide(s:String=tr("Ouvre + pour revoir la consigne.","Open + to review your task.")) = retour(s,true)
        if (!Commandes.modeleGuilde(ligne) || '?' in ligne) return aide()
        val gr = Histoire.graine(j)
        val mots = ligne.split(' ')
        val rep = mots.drop(2)
        val arg = rep.firstOrNull().orEmpty()
        if (modele.startsWith("guilde ")) {
            if ('?' !in modele && modele != ligne) return aide()
            if ('?' in modele && (!ligne.startsWith(modele.substringBefore('?')) || rep.size != modele.count { it=='?' })) return aide()
            when (modele) {
                "guilde libertes ? ? ? ?", "guilde gratuit ? ? ? ?" -> {
                    val libre = mots[1]=="libertes"
                    val cartes = if (libre) Guilde.libertesCartes(gr) else Guilde.gratuitCartes(gr)
                    val (ok,justes) = Guilde.quizJustes(cartes,rep,if (libre) "0123" else "lp")
                    if (!ok || justes.size!=cartes.size) {
                        val prefixe = if (libre) "gu.situation." else "gu.gratuit."
                        val explications = justes.map { it.n.toString()+". "+t(prefixe+it.id+".pourquoi") }
                        return aide((listOf(t("gu.quiz.faux","n" to justes.size,"total" to cartes.size))+explications).joinToString("\n"))
                    }
                }
                "guilde licence ?" -> {
                    if (Guilde.licenceCatalogue(arg)==null) return aide(t("gu.indice.licence"))
                    if (arg in Guilde.licencesTrouvees(j))
                        return aide(tr("Déjà trouvé ! Essaie un autre logiciel.","Already found! Try another program."))
                }
                "guilde faim ?" -> if (!Guilde.faimOk(arg,Guilde.faimFichiers(Guilde.fichiersDuCode(j)))) return aide(t("gu.faim.faux"))
                "guilde trou ? ?" -> if (!Guilde.trouOk(rep,gr)) return aide(t("gu.trou.faux"))
                "guilde volume ?" -> if (!Guilde.volumeOk(arg,gr)) return aide(t("gu.volume.faux"))
                "guilde disque ?" -> if (!Guilde.disqueOk(arg,gr)) return aide(t("gu.indice.disque."+Guilde.disqueErreur(arg,gr)))
                "guilde fusion" -> if (!Guilde.corrigee(j)) return aide(t("gu.indice.faute"))
                "guilde certificat" -> if (!Guilde.cleCopiee(j) || !Guilde.dansCarnet(j,"disque")) return aide(t("gu.certificat.pas_encore"))
            }
            return retour(Guilde.commande(j,ligne.substringAfter(' ')))
        }

        val docs = Guilde.documents(j).mapKeys { it.key.removePrefix("guilde/") }
        if (modele.startsWith("sed ")) {
            val faute = Guilde.faute(gr)
            val faux = faute.getString("faux")
            val juste = faute.getString("juste")
            if (ligne != "sed -i 's/$faux/$juste/' langues/fr.txt") return aide(t("gu.indice.faute"))
            val chemin = "contribution/langues/fr.txt"
            val source = docs[chemin] ?: return aide()
            val resultat = source.split('\n').joinToString("\n") { it.replaceFirst(faux,juste) }
            if (!Guilde.correctionOk(resultat,gr) || !Guilde.ecrire(j,chemin,resultat)) return aide(t("gu.indice.faute"))
            return retour("")
        }
        if (ligne != modele) return aide()
        val image = Guilde.IMAGE
        val cle = Guilde.CLE
        fun octets(nom:String) = Guilde.octets(j,"vieux_pc/$nom")
        when (mots.first()) {
            "ls" -> return retour(arbre(docs))
            "grep" -> return retour(chercher(docs,mots[1]=="-rl"))
            "head" -> {
                val n = if (mots.size==2) 10 else mots[1].drop(1).toInt()
                val chemin = if (mots.last()=="porte_cle.stl") "fabrique/porte_cle.stl" else mots.last()
                val source = docs[chemin] ?: return aide()
                return retour(source.lineSequence().take(n).joinToString("\n"))
            }
            "diff" -> {
                val a = docs["contribution/.origine/fr.txt"]?.lines() ?: return aide()
                val b = docs["contribution/langues/fr.txt"]?.lines() ?: return aide()
                if (a.size!=b.size || a==b) return aide(t("gu.indice.faute"))
                val changements = a.indices.filter { a[it]!=b[it] }.map { i ->
                    (i+1).toString()+"c"+(i+1)+"\n< "+a[i]+"\n---\n> "+b[i]
                }
                return retour(changements.joinToString("\n"),code=1)
            }
            "sha256sum" -> {
                val empreinte = sha(octets(image) ?: return aide())
                if (mots[1]=="-c") {
                    if (docs["vieux_pc/$image.sha256"]?.trimEnd() != "$empreinte  $image")
                        return aide(tr("L’empreinte ne correspond pas. Garde la clé vide.","Checksum mismatch. Leave the stick empty."))
                    return retour("$image: OK")
                }
                val lignes = mutableListOf("$empreinte  $image")
                if (mots.last()==cle) lignes.add(sha(octets(cle) ?: return aide())+"  "+cle)
                return retour(lignes.joinToString("\n"))
            }
            "dd" -> {
                val source = octets(image) ?: return aide()
                if (!Guilde.dansCarnet(j,"disque") || octets(cle)==null || sha(source)!=Guilde.imageSha() ||
                    !Guilde.ecrire(j,"vieux_pc/$cle",source.copyOf())) return aide(t("gu.indice.copie"))
                return retour(source.size.toString()+tr(" octets copiés sur la clé fictive "," bytes copied to the simulated stick ")+cle)
            }
            else -> return aide()
        }
    }
}

package fr.terminagotchi

import java.io.File

/** Les seules données visibles sont les documents du jeu. Aucun texte de mission,
 * de proposition ou de test n'est transmis à un interpréteur. */
object ObservatoireSimule {
    private fun tr(fr:String,en:String) = if (Langue.courante=="fr") fr else en

    // Différences minimales des petites listes du scénario, doublons compris.
    private fun diff(a:List<String>, b:List<String>):String {
        if (a.size>64 || b.size>64) return ""
        val commun=Array(a.size+1){IntArray(b.size+1)}
        for (i in a.indices.reversed()) for (k in b.indices.reversed())
            commun[i][k]=if (a[i]==b[k]) 1+commun[i+1][k+1] else maxOf(commun[i+1][k],commun[i][k+1])
        val resultat=mutableListOf<String>()
        var i=0
        var k=0
        while (i<a.size || k<b.size) {
            when {
                i<a.size && k<b.size && a[i]==b[k] -> { i++; k++ }
                k==b.size || i<a.size && commun[i+1][k]>=commun[i][k+1] -> resultat.add("- "+a[i++])
                else -> resultat.add("+ "+b[k++])
            }
        }
        return resultat.joinToString("\n")
    }

    private fun groupes(mots:List<String>, top:Boolean=false):String {
        val comptes=mots.groupingBy { it }.eachCount().entries
        val lignes=if (top) comptes.sortedWith(compareByDescending<Map.Entry<String,Int>> { it.value }
            .thenByDescending { it.key }).take(5) else comptes.sortedBy { it.key }
        return lignes.joinToString("\n") { it.value.toString()+" "+it.key }
    }

    fun repondre(j:Jeu,ici:File,ligne:String):Commandes.Reponse {
        fun retour(s:String,pause:Boolean=false,code:Int=0)=Commandes.Reponse(
            "Simulation • Termina\n$s",couleur=Commandes.BLEU,sansTour=pause,code=code)
        fun aide()=retour(tr("Relis la consigne avec + et réessaie.", "Read the task with + and try again."),true)
        val id=Histoire.leconId(j) ?: return aide()
        if (!Shell.educatif || id !in Observatoire.IDS || !Commandes.modeleObservation(ligne)) return aide()
        val e=Histoire.etapes(j,id).getOrNull(j.etape) ?: return aide()
        val modele=e.cmd
        val obs=Observatoire
        fun lire(rel:String)=obs.lire(j,rel)
        fun lignes(rel:String)=lire(rel)?.removeSuffix("\n")?.lines().orEmpty()
        fun ecrire(rel:String,s:String)=obs.ecrire(j,rel,s)
        fun wc(rel:String)=lire(rel)?.count { it=='\n' } ?: 0
        if (modele=="echo \"?\" > mission.txt") {
            if (!ligne.startsWith("echo \"") || !ligne.endsWith("\" > mission.txt")) return aide()
            val mission=ligne.substringAfter('"').substringBefore('"')
            val creatures=lignes("missions/creatures.txt")
            val analyse=obs.analyser(mission,listOf("creatures.txt")) { creatures.map { it.substringAfterLast(' ') }.distinct() }
            if (analyse.manque.isNotEmpty()) return retour(t("ob.assistant.pas_compris")+"\n"+
                analyse.manque.joinToString("\n") { "• "+t("ob.assistant.manque.$it") }+"\n"+t("ob.mission.exemple"),true)
            if (!ecrire("missions/mission.txt",mission+"\n")) return aide()
            return retour("✔ mission.txt\n$mission")
        }
        val question=" ?" in modele
        if (question) {
            val base=modele.substringBefore(" ?")
            if (ligne!=base && !ligne.startsWith("$base ")) return aide()
            if ((ligne==modele || ligne==base) && base=="observatoire biais") return retour(t("ob.biais.aide"),true)
        } else if (ligne!=modele) return aide()

        fun comparaison(a:List<String>,b:List<String>):Commandes.Reponse {
            val delta=diff(a,b)
            return if (delta.isEmpty()) aide() else retour(delta,code=1)
        }
        fun testTri():Commandes.Reponse {
            val ok=obs.triOk(j)
            val msg=if (ok) "✔ "+t("ob.test.reussi") else "✖ "+t("ob.test.echec",
                "obtenu" to wc("missions/tri.txt"),"attendu" to wc("missions/creatures.txt"))
            return retour(msg,code=if (ok) 0 else 1)
        }
        val texte=when {
            modele.startsWith("observatoire ") -> obs.commande(j,ligne.substringAfter(' '),ici)
            modele.startsWith("assistant ") -> obs.assistant(j,ligne.substringAfter(' '),ici)
            modele.startsWith("agent ") -> obs.agent(j,ligne.substringAfter(' '),ici)
            modele.startsWith("devine-type ") -> obs.devineType(j,ligne.substringAfter(' '),ici)
            modele.startsWith("devine-mot ") -> obs.devineMot(j,ligne.substringAfter(' '),ici)
            modele=="wc -l creatures.txt tri.txt" -> {
                val a=wc("missions/creatures.txt")
                val b=wc("missions/tri.txt")
                "$a creatures.txt\n$b tri.txt\n"+(a+b)+" total"
            }
            modele=="sort creatures.txt | diff - tri.txt" ->
                return comparaison(lignes("missions/creatures.txt").sorted(),lignes("missions/tri.txt"))
            modele=="sh test.sh" || modele=="sort creatures.txt > tri.txt && sh test.sh" -> {
                if (lire("missions/test.sh")!=obs.testSh()) return aide()
                if (modele.startsWith("sort ")) {
                    val source=lignes("missions/creatures.txt")
                    if (source.isEmpty() || !ecrire("missions/tri.txt",source.sorted().joinToString("\n",postfix="\n"))) return aide()
                }
                return testTri()
            }
            modele=="grep -n CLE config_partagee.txt" -> lignes("secrets/config_partagee.txt")
                .mapIndexedNotNull { n,s -> if ("CLE" in s) (n+1).toString()+":"+s else null }.joinToString("\n")
            modele.startsWith("sed -i ") -> {
                val propres=lignes("secrets/config_partagee.txt").filterNot { "CLE_API" in it }
                if (propres.isEmpty() || !ecrire("secrets/config_partagee.txt",propres.joinToString("\n",postfix="\n"))) return aide()
                propres.joinToString("\n")
            }
            modele.endsWith(" > .env") -> {
                if (!ecrire("secrets/.env",modele.substringAfter('"').substringBefore('"')+"\n")) return aide()
                "✔ .env"
            }
            modele=="chmod 600 .env" -> {
                if (!obs.envOk(j)) return aide()
                obs.envPrive(j)
                "-rw------- .env"
            }
            modele=="echo .env >> .gitignore" -> {
                if (!ecrire("secrets/.gitignore",lire("secrets/.gitignore").orEmpty()+".env\n")) return aide()
                "✔ .gitignore\n.env"
            }
            modele.startsWith("export ") -> modele.substringAfter('=').substringBefore(" &&").length.toString()
            modele.startsWith("diff .avant/") ->
                return comparaison(lignes("chantier/.avant/a_nourrir.txt"),lignes("chantier/a_nourrir.txt"))
            modele=="head -5 exemples.txt" -> lignes("devineur/exemples.txt").take(5).joinToString("\n")
            modele.startsWith("cut ") -> {
                val champ=modele.substringAfter("-f ").substringBefore(' ').toInt()-1
                val fichier=if ("volcan.txt" in modele) "volcan.txt" else "exemples.txt"
                groupes(lignes("devineur/$fichier").map { it.split(' ').getOrNull(champ).orEmpty() })
            }
            modele.startsWith("tr ") -> {
                val mots=obs.motsDe(lire("mots/histoire.txt"))
                if (modele.endsWith("> mots.txt")) {
                    if (!ecrire("mots/mots.txt",mots.joinToString("\n",postfix="\n"))) return aide()
                    "✔ mots.txt"
                } else groupes(mots,true)
            }
            modele.startsWith("tail ") -> {
                val mots=lignes("mots/mots.txt")
                groupes(mots.mapIndexed { n,m -> m+" "+mots.getOrNull(n+1).orEmpty() },true)
            }
            modele=="wc -l exemples.txt" -> wc("devineur/exemples.txt").toString()+" exemples.txt"
            modele=="echo \$((17 % 5))" -> (17%5).toString()
            modele=="explique rm" -> "rm · "+t("ob.q.rm.vrai")+"\n"+tr(
                "Ici, tu lis une explication. Rien n’a été supprimé.","This is an explanation. Nothing was deleted.")
            modele=="ls copies | wc -l" -> obs.copiesFaites(j).toString()
            modele=="diff invites.txt liste.txt" -> return comparaison(lignes("equipe/invites.txt"),lignes("equipe/liste.txt"))
            modele=="wc -l < liste.txt > compte.txt" -> {
                val compte=wc("equipe/liste.txt")
                if (compte==0 || !ecrire("equipe/compte.txt","$compte\n")) return aide()
                "✔ compte.txt\n$compte"
            }
            modele=="sh tests.sh" -> {
                if (lire("equipe/tests.sh")!=obs.testsSh()) return aide()
                val n=wc("equipe/liste.txt")
                val compte=obs.compteOk(j)
                val invitations=obs.documents(j).keys.count { it.startsWith("observatoire/equipe/invitations/") }==n
                val stop=lire("equipe/STOP")!=null
                fun verdict(ok:Boolean,cle:String)=if (ok) "✔ "+t("ob.tests."+cle+"_ok")
                    else "✖ "+t("ob.tests."+cle+"_ko","n" to n)
                return retour(listOf(verdict(compte,"compte"),verdict(invitations,"invitations"),verdict(stop,"stop"))
                    .joinToString("\n"),code=if (compte && invitations && stop) 0 else 1)
            }
            else -> return aide()
        }
        if (texte.isBlank()) return aide()
        return retour(texte,question && e.fs?.invoke(j)!=true)
    }
}

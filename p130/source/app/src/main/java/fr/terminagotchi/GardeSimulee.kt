package fr.terminagotchi

import org.json.JSONObject

/** Cit6 à cit9. Le coffre conserve les textes de la partie, jamais des chemins à ouvrir. */
object GardeSimulee {
    private const val BASE = "citadelle/"
    private const val COFFRE = "coffre_de_secours.tar"
    private const val REPONSE = "citadelle/altere.txt"
    private fun etat(j: Jeu) = j.module("gardeSimulee")
    private fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
    private fun cible() = Citadelle.donnees().getString("tresor_altere")
    private fun empreintes(docs: Map<String,String>) =
        docs.entries.joinToString("") { "${Citadelle.sha(it.value)}  ${it.key}\n" }

    // L'identité des fantômes vient exclusivement du scénario. Ne jamais interpréter un PID.
    private fun fantomes(): Map<Int,String> {
        val d = Citadelle.donnees()
        val noms = d.getJSONArray("processus")
        return (0 until noms.length()).associate { d.getInt("pid_fictif")+it*7 to noms.getString(it) }
    }
    fun calmes(j: Jeu) = etat(j).optBoolean("observes") && etat(j).optBoolean("calmes")
    fun desarme(j: Jeu) = etat(j).optBoolean("desarme")
    fun identifie(j: Jeu) = DocumentsJeu.sorties(j)[REPONSE]?.trim() == cible().substringBeforeLast('.')
    private fun archive(j: Jeu): Map<String,String>? {
        val e = etat(j)
        val coffre = e.optJSONObject("archive") ?: return null
        val noms = Citadelle.parchemins().keys
        if (coffre.length()!=noms.size || noms.any { !coffre.has(it) }) return null
        val textes = noms.associateWith { coffre.optString(it) }
        return textes.takeIf { empreintes(it) == e.optString("empreintes") }
    }
    fun sauve(j: Jeu) = archive(j) != null
    fun restaure(j: Jeu) = sauve(j) && etat(j).optBoolean("restaure")
    fun nettoye(j: Jeu) = restaure(j) && etat(j).optBoolean("nettoye")

    fun documents(j: Jeu): Map<String,String?> {
        val result = linkedMapOf<String,String?>()
        fun doc(nom: String, texte: String?) { result[BASE+nom] = texte }
        doc("cadeau.sh",Citadelle.cadeau())
        for (i in 1..2) doc("bac_a_sable/tresor_$i.txt",t("cit.meuble.bac"))
        val tresor = Citadelle.tresor()
        doc("empreintes_tresor.sha256",empreintes(tresor))
        for ((nom,texte) in tresor) doc(nom,if (nom=="tresor/"+cible()) texte+"?\n" else texte)
        result[REPONSE] = DocumentsJeu.sorties(j)[REPONSE]
        val copie = archive(j)
        val textes = copie ?: Citadelle.parchemins()
        val e = etat(j)
        val verrou = e.has("archive")
        doc(COFFRE,copie?.keys?.joinToString("\n"))
        doc("parchemins.sha256",if (verrou) e.optString("empreintes") else empreintes(textes))
        doc(Citadelle.MARQUE_VERROU,if (verrou) t("cit.verrou.frappe") else null)
        for ((nom,texte) in textes) {
            doc(nom,if (!verrou || (copie!=null && e.optBoolean("restaure"))) texte else null)
            doc(nom.removeSuffix(".txt")+".verrou",if (verrou && !e.optBoolean("nettoye")) "🔒" else null)
        }
        return result
    }

    fun repondre(j: Jeu, ligne: String): Commandes.Reponse {
        val e = etat(j)
        fun retour(s: String, pause: Boolean=false, code: Int=0) =
            Commandes.Reponse("Simulation • Termina\n$s",couleur=Commandes.BLEU,sansTour=pause,code=code)
        fun aide() = retour(tr("Relis la consigne avec +.", "Review the task with +."),true)
        val c = Histoire.leconCourante(j) ?: return aide()
        val modele = c.etapes[j.etape].cmd
        val relire = ligne=="citadelle ps" && c.id=="cit7" && j.etape>0
        if (!relire && Commandes.modeleGarde(ligne) != modele) return aide()
        val docs = documents(j)
        fun lire(nom: String) = docs[BASE+nom]
        fun verifier(noms: Set<String>, manifeste: String): Pair<List<String>,List<String>> {
            val lignes = lire(manifeste).orEmpty().lines()
            val erreurs = noms.filter { nom ->
                val contenu = lire(nom)
                contenu==null || Citadelle.sha(contenu)+"  "+nom !in lignes
            }
            return noms.map { it+": "+if(it in erreurs) tr("ÉCHEC","FAILED") else "OK" } to erreurs
        }
        val texte = when (if (relire) ligne else modele) {
            "grep rm cadeau.sh" -> DocumentsJeu.lignes(lire("cadeau.sh") ?: return aide(),"rm").joinToString("\n")
            "chmod -x cadeau.sh" -> {
                if ((1..2).any { lire("bac_a_sable/tresor_$it.txt")==null }) return aide()
                e.put("desarme",true)
                "-rw-r--r--  cadeau.sh"
            }
            "citadelle ps" -> {
                if (!relire) e.put("observes",true)
                if (calmes(j)) t("cit.ps.aucun") else "PID   "+tr("Fantôme","Ghost")+"\n"+
                    fantomes().entries.joinToString("\n") { "${it.key}  ${it.value}" }
            }
            "kill ?" -> {
                val ids = ligne.split(' ').drop(1)
                val attendus = fantomes().keys.map { it.toString() }
                if (!e.optBoolean("observes") || ids.sorted()!=attendus.sorted())
                    return retour(tr("Relis citadelle ps. Donne les deux numéros fictifs une seule fois chacun.",
                        "Read citadelle ps again. Enter both fictional numbers once each."),true)
                e.put("calmes",true)
                t("cit.ps.aucun")
            }
            "citadelle tableau" -> {
                if (!calmes(j)) return aide()
                val ouverts = if (CitadelleSimulee.mode(j,BASE+"coffre.txt")=="-rw-------") 0 else 1
                Citadelle.tableau(Citadelle.glitchs(j).size,0,ouverts).joinToString("\n") { (nom,n,ok) ->
                    (if (ok) "✔ " else "✖ ")+t("cit.tableau.$nom")+"  "+n
                }
            }
            "sha256sum tresor/carte.txt" -> Citadelle.sha(lire("tresor/carte.txt") ?: return aide())+"  tresor/carte.txt"
            "sha256sum -c empreintes_tresor.sha256" -> {
                val (rapport,erreurs) = verifier(Citadelle.tresor().keys,"empreintes_tresor.sha256")
                if (erreurs != listOf("tresor/"+cible())) return aide()
                e.put("objet",erreurs.single().substringAfter('/'))
                return retour(rapport.joinToString("\n"),code=1)
            }
            "echo ? > altere.txt" -> {
                val reponse = ligne.split(' ')[1]
                if (reponse+".txt" != e.optString("objet") || reponse+".txt" != cible())
                    return retour(tr("Cherche la ligne ÉCHEC et écris le nom sans .txt.",
                        "Find the FAILED line and enter its name without .txt."),true)
                DocumentsJeu.ecrire(j,REPONSE,reponse+"\n")
                "$reponse → altere.txt"
            }
            "tar cf coffre_de_secours.tar parchemins" -> {
                if (e.has("archive")) return aide()
                val textes = Citadelle.parchemins().keys.associateWith { lire(it) ?: return aide() }
                e.put("archive",JSONObject(textes)).put("empreintes",empreintes(textes))
                "$COFFRE\n"+textes.keys.joinToString("\n")+"\n"+t("cit.verrou.frappe")
            }
            "tar xf coffre_de_secours.tar" -> {
                val copie = archive(j) ?: return retour(tr("Coffre incomplet. Aucun changement.",
                    "Incomplete backup. Nothing changed."),true)
                e.put("restaure",true)
                copie.keys.joinToString("\n")
            }
            "rm -f parchemins/*.verrou" -> {
                if (!restaure(j)) return aide()
                e.put("nettoye",true)
                "✓ *.verrou → 0"
            }
            "sha256sum -c parchemins.sha256" -> {
                if (!nettoye(j)) return aide()
                val (rapport,erreurs) = verifier(Citadelle.parchemins().keys,"parchemins.sha256")
                if (erreurs.isNotEmpty()) return aide()
                rapport.joinToString("\n")
            }
            else -> return aide()
        }
        return retour(texte,relire)
    }
}

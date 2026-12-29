package fr.terminagotchi

/** Le Poste travaille uniquement sur les données du scénario. */
object ControleSimule {
    private fun tr(fr:String,en:String) = if (Langue.courante=="fr") fr else en

    fun repondre(j:Jeu,id:String,modele:String,ligne:String):Commandes.Reponse {
        fun retour(s:String,pause:Boolean=false) = Commandes.Reponse(
            "Simulation • Termina\n$s",couleur=Commandes.BLEU,sansTour=pause)
        fun aide(s:String=tr("Ouvre + pour revoir la consigne.","Open + to review your task.")) = retour(s,true)
        if (id !in setOf("ct5","ct6","ct8","ct7") || !Commandes.modeleControle(ligne)) return aide()
        val graine = Histoire.graine(j)
        fun question(nom:String) = when(nom) {
            "cron" -> Controle.lignesCron(j,emptyList())
            "familles" -> Controle.lignesFamilles(j,emptyList())
            "construire" -> Controle.lignesConstruire(j,emptyList())
            "rayons" -> Controle.lignesRayons(j,emptyList())
            "ps" -> Controle.lignesPs(j)
            else -> emptyList()
        }.joinToString("\n")

        if (modele=="kill ?") {
            if (ligne=="controle ps") return aide(question("ps"))
            if (!ligne.startsWith("kill ")) return aide()
            val pid = ligne.substringAfter(' ').toIntOrNull() ?: return aide()
            val cible = Controle.vivants(j).firstOrNull { it.first==pid }
                ?: return aide(tr("Ce numéro est absent. Relis controle ps.","That ID is missing. Review controle ps."))
            if (cible.second==Controle.VEILLEUR) return aide(t("ct.veilleur.texte"))
            return retour(Controle.lignesArrete(j,pid.toString()).joinToString("\n"))
        }

        if ('?' in modele) {
            val nom = modele.split(' ')[1]
            val prefixe = "controle $nom"
            if (ligne==prefixe || ligne==modele) return aide(question(nom).ifBlank {
                tr("Remplace le ? dans la consigne.","Replace the ? in the task.") })
            if (!ligne.startsWith("$prefixe ") || '?' in ligne) return aide()
            val arg = ligne.removePrefix("$prefixe ")
            val rep = arg.split(' ')
            val ok = when (nom) {
                "cron" -> {
                    val champs = arg.removeSurrounding("\"")
                    if (champs.split(' ').size!=5 || !Controle.cronOk(champs,graine))
                        return aide(t("ct.indice.rep.cron")+"\n"+question("cron"))
                    true
                }
                "distribution" -> Controle.distributionOk(arg,mapOf("ID" to "android","NAME" to "Android"))
                "useradd" -> {
                    val equipage = Controle.documents(j)["controle/equipage.txt"] ?: return aide()
                    Controle.equipageAjoute(equipage,arg).second != null
                }
                "construire" -> Controle.ordreConstruire(Controle.construireColis(graine),rep).first=="ok"
                "familles","rayons" -> {
                    val familles = nom=="familles"
                    val cartes = if (familles) Controle.famillesCartes(graine) else Controle.rayonsCartes(graine)
                    val (forme,justes) = Controle.quizJustes(cartes,rep,if(familles) "dap" else "pbdic")
                    forme && justes.size==cartes.size
                }
                else -> return aide()
            }
            // Les explications du quiz conservent les cartes justes. Seuls les succès sont inscrits.
            val texte = Controle.commande(j,ligne.substringAfter(' '))
            return retour(texte,!ok)
        }

        if (ligne!=modele) return aide()
        when {
            ligne.startsWith("echo ") -> {
                if (!Controle.ajouterRonde(j)) return aide()
                return retour(tr("Ronde ajoutée au tableau fictif. Rien ne sera exécuté.",
                    "Round added to the simulated schedule. Nothing will run."))
            }
            ligne=="tail -2 equipage.txt" -> {
                val equipage = Controle.documents(j)["controle/equipage.txt"] ?: return aide()
                return retour(equipage.trimEnd().lines().takeLast(2).joinToString("\n"))
            }
            ligne=="controle tableau" && (!Controle.veilleurVivant(j) || Controle.suspectsVivants(j).isNotEmpty()) -> return aide()
        }
        val resultat = Controle.commande(j,ligne.substringAfter(' '))
        // Les données variables doivent être consultables avant de répondre, même après reprise.
        val suite = when (ligne) {
            "controle reveils" -> if (j.etape==0) question("cron") else ""
            "controle dependances" -> question("construire")
            "controle conteneurs" -> question("rayons")
            else -> ""
        }
        return retour(if (suite.isBlank()) resultat else resultat+"\n\n"+suite)
    }
}

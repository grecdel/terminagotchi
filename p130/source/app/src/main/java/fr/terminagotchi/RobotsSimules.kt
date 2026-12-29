package fr.terminagotchi

import java.io.File

/** Les recettes affichées décrivent deux comportements finis. Aucun texte n'est interprété. */
object RobotsSimules {
    private fun tr(fr:String,en:String) = if (Langue.courante=="fr") fr else en
    fun cerveau(j:Jeu) = when (Atelier.etat(j).optString("programme")) {
        "exemple" -> Atelier.cerveauExemple()
        "condition" -> Atelier.cerveauMalin()
        else -> null
    }

    fun documents(j:Jeu):Map<String,String?> {
        val docs = Atelier.meubles(j).mapValues { it.value.toString() }.toMutableMap()
        docs["robots/"+Atelier.CARNET] = Atelier.carnet(j)
        for (nom in listOf("led","moteur","capteur_distance"))
            docs["robots/robot/$nom"] = Atelier.lireRobot(j,nom)+"\n"
        return docs + mapOf("robots/cerveau.sh" to cerveau(j),
            "robots/robot/journal.txt" to Atelier.etat(j).optString("lignes").ifEmpty { null })
    }

    // L'état du capteur est recalculé après chaque pas, y compris les rotations.
    private fun boucle(j:Jeu,defi:Boolean):String? {
        val c=Atelier.etat(j)
        if (defi) {
            val d=c.optJSONObject("defi") ?: return null
            if (d.optInt("pas",-1)!=0 || d.optBoolean("fini") || cerveau(j)!=Atelier.cerveauMalin()) return null
        } else if (cerveau(j)!=Atelier.cerveauExemple() || !Atelier.dansCarnet(j,"essai_debut")) return null
        val lignes=mutableListOf<String>()
        repeat(if (defi) 20 else 10) { i ->
            val cm=Atelier.capteur(j)
            val action=if (defi && cm<10) "droite" else "avance"
            c.put("moteur",action)
            lignes.add((i+1).toString()+" · $cm cm → $action")
            lignes.addAll(Atelier.lignesPas(j,compact=true))
        }
        return (lignes + Atelier.dessinGrille(Atelier.cleArene(j),Atelier.robot(j))).joinToString("\n")
    }

    fun repondre(j:Jeu,ici:File,ligne:String):Commandes.Reponse {
        fun resultat(s:String,pause:Boolean=false)=Commandes.Reponse("Simulation • Termina\n$s",
            couleur=Commandes.BLEU,sansTour=pause)
        fun aide()=resultat(tr("Relis la consigne avec +. Tu peux réessayer.",
            "Read the task with + and try again."),true)
        val id=Histoire.leconId(j) ?: return aide()
        if (!Shell.educatif || id !in Atelier.IDS || !Commandes.modeleRobot(ligne) || ici!=Atelier.dossier(j)) return aide()
        val modele=Histoire.etapes(j,id).getOrNull(j.etape)?.cmd ?: return aide()
        val c=Atelier.etat(j)
        if (modele.contains(" ?")) {
            val sujet=modele.substringBefore(" ?")
            if (ligne!=sujet && !ligne.startsWith("$sujet ")) return aide()
            val cle=sujet.substringAfter(' ')
            if (ligne == modele && cle in setOf("verite","choix")) return resultat(
                Atelier.commande(j,cle,ici),true)
            val texte=Atelier.commande(j,ligne.removePrefix("atelier "),ici)
            return resultat(texte,ligne==sujet || ligne==modele || !Atelier.dansCarnet(j,cle))
        }
        if (modele=="edite cerveau.sh" && ligne.startsWith(modele)) {
            if (cerveau(j)!=Atelier.cerveauExemple()) return aide()
            if (ligne!="$modele droite avance") return resultat(Atelier.cerveauExemple()+tr(
                "Choisis une action pour chaque cas. Sous 10 cm, évite le mur. Sinon, progresse. Exemple de format : edite cerveau.sh ACTION ACTION (droite ou avance).",
                "Choose one action per case. Under 10 cm, avoid the wall. Otherwise move ahead. Format: edite cerveau.sh ACTION ACTION (droite = right, avance = forward)."),true)
            c.put("programme","condition")
            return resultat(Atelier.cerveauMalin())
        }
        if (ligne!=modele) return aide()
        fun effet(cle:String,valeur:Any,message:String):String {
            c.put(cle,valeur)
            return message
        }
        val texte=when {
            modele.startsWith("echo ") -> {
                val cible=modele.substringAfter(" > robot/")
                val valeur=modele.substringAfter(' ').substringBefore(' ')
                if (cible=="led" && valeur in listOf("0","1"))
                    effet(cible,valeur,t("at.robot.led_$valeur"))
                else if (cible=="moteur" && valeur in listOf("avance","droite"))
                    effet(cible,valeur,"robot/moteur ← $valeur\n"+tr("Pour agir : atelier pas","To move: atelier pas"))
                else return aide()
            }
            modele=="atelier pas" -> {
                val attendu=if (j.etape==2) "avance" else "droite"
                if (Atelier.lireRobot(j,"moteur")!=attendu) return aide()
                Atelier.lignesPas(j).joinToString("\n")
            }
            modele.startsWith("[ 5 ") -> {
                val nombres=Atelier.nombres(modele)
                if (nombres[0]<nombres[1]) "vrai" else "faux"
            }
            modele.startsWith("d=") -> if (Atelier.capteur(j)<10) "obstacle" else "libre"
            modele.startsWith("for i in 1 ") -> List(3) { Atelier.capteur(j) }.joinToString("\n")
            modele=="cp cerveau_exemple.sh cerveau.sh" -> effet("programme","exemple",Atelier.cerveauExemple())
            modele.startsWith("for i in ") -> boucle(j,id=="at5") ?: return aide()
            modele=="tail -5 robot/journal.txt" -> c.optString("lignes").trimEnd().lines().takeLast(5)
                .joinToString("\n").ifEmpty { return aide() }
            modele=="atelier lampe" -> effet("lampe",true,"🤖 💡 "+tr("Lampe fictive","Simulated light"))
            modele=="atelier vibration" -> effet("vibration",300,"🤖 〰 300 ms "+tr("dans le jeu","in the game"))
            modele=="atelier batterie" -> effet("batterie",75,"🤖 🔋 75 % "+tr("dans le jeu","in the game"))
            modele=="atelier telephone" -> t("at.telephone.titre")+"\n"+tr(
                "Un capteur mesure la charge. La lampe et le moteur sont des actionneurs. Ici, tout est simulé.",
                "A sensor measures charge. The light and motor are actuators. Everything here is simulated.")
            modele.startsWith("atelier ") -> Atelier.commande(j,modele.removePrefix("atelier "),ici)
            else -> return aide()
        }
        return resultat(texte)
    }
}

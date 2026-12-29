package fr.terminagotchi

import java.io.File

/** Un même profil de jeu pour quatre chapitres. Aucun appel au système du téléphone. */
object PosteSimule {
    const val PATH = "/system/bin:/jeu/bin:/outils"
    private const val MODULE = "posteSimule"
    fun cartonRange(j: Jeu) = j.extra.optJSONObject(MODULE)?.optBoolean("range") == true
    fun journal(j: Jeu, nom: String) = j.extra.optJSONObject(MODULE)?.optString(nom).orEmpty()

    fun noter(j: Jeu, nom: String, etiquette: String, texte: String) {
        val vague = nom == Controle.REGISTRE && when (etiquette) {
            "vague" -> texte.endsWith("(lancee)")
            "tableau" -> texte.endsWith("(gagne)")
            else -> false
        }
        if (!vague && !texte.endsWith("(ok)")) return
        val autres = journal(j,nom).lines().filter { it.isNotBlank() && !it.startsWith("[$etiquette]") }
        val ligne = "[$etiquette] " + texte.take(180)
        j.module(MODULE).put(nom, (autres.takeLast(39) + ligne).joinToString("\n"))
    }

    fun documents(j: Jeu): Map<String,String?> = mapOf(
        "salle_des_machines/vieux_carton.bin" to if (cartonRange(j)) null else "",
    ) + (if (Histoire.ouvert(j,"machinerie")) Machines.documents(j) else emptyMap()) + if (Histoire.ouvert(j,"controle")) Controle.documents(j) else emptyMap()

    private const val PS = "PID STAT NAME\n1   S    init\n42  R    termina\n73  S    veilleur"
    private val mesures = mapOf(
        "echo \$home" to Racine.HOME,
        "echo \$path | tr ':' '\\n'" to PATH.replace(':','\n'),
        "export couleur=bleu; sh -c 'echo \$couleur'" to "bleu",
        ". ./sac_a_dos.sh; echo \$poste" to "controle",
        "free -h" to "        total  used  free\nMem:     8Gi   2Gi   6Gi",
        "df -h" to "Filesystem Size Used Avail Use%\nTermina    16Gi  8Gi   8Gi  50%",
        "du -sh *" to "293K  vieux_carton.bin",
        "du -sh ~/terrain_terminagotchi" to "12M  ~/terrain_terminagotchi",
        "uptime" to "10:15  up 1:15",
        "uname -a" to "Linux termina ${Machines.noyau()} aarch64",
        "getprop ro.product.model" to "Termina Pixel-4",
        "ps" to PS, "ps -a | wc -l" to PS.lines().size.toString(),
        "date" to "2030-01-01 10:15 UTC",
        "nproc" to Machines.coeurs().toString(),
        "head -5 /proc/cpuinfo" to "processor : 0\nmodel name : Pixel-4\n\nprocessor : 1\nmodel name : Pixel-4",
        "grep -c ^processor /proc/cpuinfo" to Machines.coeurs().toString(),
        "printf '%x\\n' 65" to 65.toString(16),
        "echo -n a | xxd -b" to "00000000: ${Machines.bits(65)}  A",
        "wc -c photo.bin" to "1048576 photo.bin",
        "uname -r" to Machines.noyau(), "uname -srm" to "Linux ${Machines.noyau()} aarch64",
        "getprop ro.build.version.release" to "16", "which ls" to "/system/bin/ls",
        "echo $$" to "42", "ls /proc/$$" to "status",
        "head -3 /proc/$$/status" to "Name: termina\nState: R\nPid: 42",
        "top -n 1 | head -5" to "3 tasks • 1 running\n$PS"
    )

    fun repondre(j: Jeu, ici: File, ligne: String): Commandes.Reponse {
        fun tr(fr: String, en: String) = if (Langue.courante == "fr") fr else en
        fun retour(s: String, pause: Boolean = false) = Commandes.Reponse(
            "Simulation • Termina\n$s", couleur = Commandes.BLEU, sansTour = pause)
        fun aide(s: String) = retour(s,true)
        val suite = tr("Ouvre + pour voir la prochaine étape.", "Open + to see the next step.")
        val c = Histoire.leconCourante(j) ?: return aide(suite)
        if (!Commandes.modelePoste(ligne) || c.chap.id !in setOf("machines","dortoir","machinerie","controle") ||
            j.niveau < c.niveau) return aide(suite)
        if (ici != File(j.terrain,c.chap.piece))
            return aide(tr("Rejoins la salle avec ", "Go to the room with ") + "cd ~/terrain_terminagotchi/${c.chap.piece}")
        val modele = c.etapes[j.etape].cmd.lowercase()
        val graine = Histoire.graine(j)
        val args = ligne.split(' ').drop(2)
        val arg = args.joinToString(" ")
        val attendu = modele.substringBefore(" ?")
        if (ligne == "machines monte 1" && attendu == ligne)
            return aide(Machines.lignesCatalogue("ecole").joinToString("\n"))
        val lecture = mesures[if (ligne == "df -h .") "df -h" else ligne]
        val deja = c.etapes.take(j.etape).any { it.cmd.lowercase() == ligne }
        if (ligne != modele && !(modele.endsWith(" ?") && ligne.startsWith("$attendu "))) {
            if (deja && ligne == "grep -c alerte carnet_de_bord.log") return aide(Controle.nbAlertes(graine).toString())
            if (deja && lecture != null) return aide(lecture)
            if (deja && ligne == "du -sh entrepot/*") return aide(caisses(graine))
            if (deja && ligne in setOf("machines reveil","machines orchestre","machines range"))
                return aide(cartes(j,ligne,emptyList()).joinToString("\n"))
            return aide(suite)
        }
        if (lecture != null) {
            val note = when (ligne) {
                "getprop ro.build.version.release" -> if (c.id=="ct6") tr("Poste simulé · Android", "Simulated station · Android") else ""
                "ps -a | wc -l" -> tr("Trois programmes et une ligne de titres.", "Three programs and one header line.")
                "du -sh *" -> tr("Seul le carton du jeu peut être rangé.", "Only the game box can be put away.")
                "free -h" -> tr("Lis la colonne total pour la mémoire vive.", "Read the total column for RAM.")
                else -> ""
            }
            return retour("$lecture\n$note".trimEnd())
        }
        val lignes = when (attendu) {
            "rm vieux_carton.bin" -> {
                if (cartonRange(j)) return aide(suite)
                j.module(MODULE).put("range",true)
                return retour(tr("Carton rangé. Le disque gagne 293 Kio.", "Box put away. The disk gains 293 KiB."))
            }
            "machines coeurs" -> {
                if (arg.toIntOrNull() != Machines.coeurs()) return aide(tr("Relis nproc et remplace ? par le nombre de cœurs.", "Read nproc again and replace ? with the core count."))
                Machines.lignesCoeurs(j,arg)
            }
            "machines memoire" -> {
                if (!Machines.memoireOk(arg,Machines.memoireKio())) return aide(tr("Relis free -h et cherche le total en Gio.", "Read free -h again and look for the total in GiB."))
                Machines.lignesMemoire(j,arg)
            }
            "machines ouvre" -> Machines.lignesOuvre(j)
            "machines monte 1" -> {
                val choix = args.drop(1)
                val pb = Machines.montage(choix,"ecole").problemes
                if (pb.isNotEmpty()) return aide(Machines.lignesProbleme(pb).joinToString("\n") + "\n" +
                    tr("Relis les pièces avec machines monte 1.", "Review the parts with machines monte 1."))
                Machines.lignesMonte(j,args)
            }
            "machines interrupteurs" -> {
                if (arg != "pixel") return aide(tr("Utilise le mot fictif Pixel.", "Use the pretend name Pixel."))
                Machines.lignesInterrupteurs(j,"Pixel")
            }
            "machines allume" -> {
                val lettre = Machines.lettreDefi(j.nom)
                if (arg != Machines.bits(lettre.code)) return aide(tr("Pour $lettre, forme ${lettre.code} avec 8 bits.", "For $lettre, make ${lettre.code} using 8 bits."))
                Machines.lignesAllume(j,arg)
            }
            "machines unites" -> Machines.lignesUnites(j,"1048576")
            "machines reveil", "machines orchestre", "machines range" -> {
                val resultat = cartes(j,attendu,args)
                if (args.isNotEmpty() && !resultat.first().startsWith("✔"))
                    return aide(resultat.joinToString("\n") + "\n" + tr("Relis les cartes avec ", "Review the cards with ") + attendu)
                resultat
            }
            "machines licences" -> Machines.lignesLicences(j)
            "machines boite" -> Machines.lignesBoite(j)
            "controle path", "controle alertes" -> {
                val path = attendu == "controle path"
                val cle = if (path) "path" else "alertes"
                val n = if (path) Controle.dossiersPath(PATH).size else Controle.nbAlertes(graine)
                if (arg.toIntOrNull() != n) return aide(if (path)
                    tr("Compte les lignes de PATH.", "Count the lines in PATH.")
                    else tr("Relis le nombre affiché par grep -c.", "Check the number shown by grep -c."))
                Controle.noter(j,cle,"$n (ok)")
                listOf(t("ct.$cle.ok","n" to n),t("ct.$cle.morale"))
            }
            "controle journal" -> {
                Controle.noter(j,"journal","pose (ok)")
                listOf(t("ct.journal.titre"), "carnet_de_bord.log")
            }
            "tail -n 5 carnet_de_bord.log" -> Controle.journalLignes(graine).takeLast(5)
            "grep -c alerte carnet_de_bord.log" -> return retour(Controle.nbAlertes(graine).toString())
            "logcat -d -t 5" -> Controle.journalLignes(graine).takeLast(5).map { "I/Termina $it" }
            "controle habitants" -> Controle.lignesHabitants(j)
            "sleep 5" -> return retour(tr("Cinq secondes simulées. Le programme reprend.", "Five simulated seconds. The program resumes."))
            "du -sh entrepot/*" -> return retour(caisses(graine))
            "controle entrepot" -> {
                if (!Controle.caisseOk(arg,graine)) return aide(tr("Compare les tailles avec du -sh entrepot/* et donne le nom de la plus lourde.", "Compare sizes with du -sh entrepot/* and name the largest box."))
                val nom = Controle.caisseLourde(graine)
                Controle.noter(j,"entrepot","$nom (ok)")
                listOf(t("ct.entrepot.ok","caisse" to nom,"kio" to Controle.caisses(graine).first { it.first == nom }.second),t("ct.entrepot.morale"))
            }
            "controle jauges" -> Controle.lignesJauges(j)
            else -> return aide(suite)
        }
        return retour(lignes.joinToString("\n"))
    }

    private fun caisses(graine: String) = Controle.caisses(graine).joinToString("\n") { (nom,k) -> "$k K  entrepot/$nom.bin" }

    private fun cartes(j: Jeu, cle: String, args: List<String>) = when (cle) {
        "machines reveil" -> Machines.lignesReveil(j,args)
        "machines orchestre" -> Machines.lignesOrchestre(j,args)
        else -> Machines.lignesRange(j,args)
    }
}

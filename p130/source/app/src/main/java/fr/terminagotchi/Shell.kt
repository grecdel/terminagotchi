package fr.terminagotchi

import java.io.File
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.StandardOpenOption.READ

/** Interpréteur éducatif. Même politique pour tous les profils, y compris avec aide adulte.
 * Les textes sont des données. Aucun exécutable, interpréteur hôte ni fichier de démarrage. */
class Shell(private val home: File) {
    private val terrain = File(home, ZONE)
    var dossier: File = home
        set(value) { field = if (!value.toPath().startsWith(File(terrain, COFFRE).toPath()) && accessible(value) && (pieceVirtuelle(value) || value.isDirectory)) value else home }
    var precedent: File? = null
    var journal: () -> List<String> = { emptyList() }
    var code = 0
    @Volatile var interrompu = false
        private set
    @Volatile private var actif = false

    companion object {
        // Aucun choix dans la saisie, les extras ou la sauvegarde ne lève ce verrou.
        val educatif: Boolean get() = true
        private const val ZONE = "terrain_terminagotchi"
        private const val MAX = 512
        private const val COFFRE = ".objets-ranges"
        private const val PROTECTION = ".repas-lecture"
        private const val LIVRE = "etagere_c/coin_poussiereux/livre_des_abysses.txt"
        private const val PHARE = "http://localhost:8042"
        private val modeles = setOf(
            "rmdir debarras",
            "rm -r vieille_cabane",
            "echo pomme > nid/repas.txt",
            "grep pomme nid/repas.txt",
            "ls -R",
            "mv fouillis/ours_en_peluche.txt ../nid/",
            "cp nid/repas.txt nid/secours.txt",
            "mv nid/secours.txt reserve.txt",
            "rm reserve.txt",
            "id",
            "chmod 444 nid/repas.txt",
            "echo poire >> nid/repas.txt",
            "cat /etc/hostname", "hostname",
            "cat /etc/hosts",
            "ls -l /etc/hostname",
            "find . -name \"*abysses*\"",
            "grep -rn TRESOR .",
            "head -n 3 $LIVRE",
            "wc -l $LIVRE",
            "cat $LIVRE | grep Abyssor",
            "ls | wc -l",
            "echo banane > courses.txt",
            "echo pomme >> courses.txt",
            "echo cerise >> courses.txt",
            "sort courses.txt", "sort courses.txt > triee.txt",
            "cat courses.txt | grep pomme",
            "ifconfig",
            "ping -c 3 localhost", "ping -c 3 127.0.0.1",
            "nslookup localhost",
            "grep feu annuaire.txt",
            "curl -I $PHARE/",
            "curl -I $PHARE/volcan_perdu",
            "curl -s $PHARE/eau | head -n 3",
            "curl -o colis.html $PHARE/feu",
            "port teleporteur",
            "echo \"Bienvenue sur mon quai\" > quai/index.html",
            "serveur 8000",
            "serveur stop",
            "curl http://localhost:8000",
        )
        fun aide() = when (Langue.courante) {
            "fr" -> "🔒 Essaie ls pour voir les dossiers, ou indice pour la suite."
            "en" -> "🔒 Try ls to see folders, or indice for a hint."
            else -> "🔒 " + t("term.aide_pour_aide")
        }
        fun lectureSeule(zone: File) = Files.isRegularFile(File(zone,PROTECTION).toPath(), NOFOLLOW_LINKS)

        private val nom = Regex("""[\p{L}\p{N}_.-]{1,96}""")
        private val texte = Regex("""[\p{L}\p{M}\p{N} .,!?'’_-]*""")
        private val options = setOf("-a", "-l", "-la", "-al", "-A")
        private fun cheminSimple(p: String): Boolean {
            if (p == "/" || p == "~" || p == ".") return true
            val v = p.removePrefix("~/").removePrefix("/").removeSuffix("/")
            return v.split('/').all { it != COFFRE && it != PROTECTION && it != ".." && nom.matches(it) }
        }

        // Trois trajets fixes entre rayons, jamais de résolution libre de « ../ ».
        private val trajets = mapOf(
            "cd ../copie_de_mon_ami" to ("album" to "copie_de_mon_ami"),
            "cd ../album" to ("empreintes" to "album"),
            "cd ../empreintes" to ("album" to "empreintes")
        )
        /** Validation commune à la saisie, à la file et à l'exécution. */
        fun exercice(ligne: String): Boolean {
            if (ligne.length !in 1..MAX || ligne.any { it.isISOControl() }) return false
            if (ligne.trim() in trajets || ligne.trim() in modeles) return true
            val mots = ligne.trim().split(Regex(" +"))
            val args = mots.drop(1)
            return when (mots.first()) {
                "pwd", "whoami" -> args.isEmpty()
                "echo" -> texte.matches(args.joinToString(" "))
                "ls" -> args.dropWhile { it in options }.let { it.isEmpty() ||
                    (it.size == 1 && !it[0].startsWith("-") && cheminSimple(it[0])) }
                "cd" -> args.isEmpty() || (args.size == 1 && (args[0] in setOf("..", "-") || cheminSimple(args[0])))
                "touch" -> args.size == 1 && args[0] != "brouillon.tmp" && cheminSimple(args[0]) && !args[0].startsWith("-")
                "mkdir", "cat" -> args.size == 1 && cheminSimple(args[0]) && !args[0].startsWith("-")
                else -> false
            }
        }
    }

    init { Racine.preparer(home) }

    fun interrompre(): Boolean {
        if (!actif) return false
        interrompu = true
        return true
    }

    fun virtuel(): String = Racine.virtuel(home, dossier.path)
    fun chemin(): String = virtuel().let { if (Racine.dansCamp(it)) "~" + it.removePrefix(Racine.HOME) else it }

    // Seuls les décors privés et le terrain sont montés. Ne jamais résoudre /proc ou /dev sur l'hôte.
    private fun zoneVirtuelle(f: File) = f.toPath().startsWith(File(terrain, "crypte").toPath()) ||
        f.toPath().startsWith(File(terrain, "citadelle/boites").toPath())
    private fun accessible(f: File) = if (zoneVirtuelle(f)) {
        f.toPath().normalize() == f.toPath() && (pieceVirtuelle(f) || f.relativeTo(terrain).path in documentsJeu())
    } else visible(f)

    private fun visible(f: File): Boolean {
        if (f == home) return true
        val decor = Racine.dossier(home)
        val base = when {
            f.toPath().startsWith(terrain.toPath()) -> terrain
            f.toPath().startsWith(decor.toPath()) -> decor
            else -> return false
        }
        if (f.toPath().normalize() != f.toPath()) return false
        // La Crypte et les boîtes sont virtuelles, y compris sur les anciennes parties.
        if (zoneVirtuelle(f)) return false
        var p = f
        while (true) {
            if (Files.isSymbolicLink(p.toPath())) return false
            if (p == f && Files.isRegularFile(p.toPath(), NOFOLLOW_LINKS)) {
                // Un fichier déjà lié à un autre emplacement ne fait pas partie du terrain.
                val liens = try { Files.getAttribute(p.toPath(), "unix:nlink", NOFOLLOW_LINKS) as? Number }
                    catch (_: Exception) { null }
                if (liens?.toLong() != 1L) return false
            }
            if (p == base) return true
            p = p.parentFile ?: return false
        }
    }

    private fun cible(arg: String): File? {
        if (arg == "-") return precedent?.takeIf { !it.toPath().startsWith(File(terrain, COFFRE).toPath()) && accessible(it) }
        if (arg != ".." && arg.isNotEmpty() && !cheminSimple(arg)) return null
        val v = Racine.resoudre(virtuel(), arg)
        val f = when {
            Racine.dansCamp(v) -> Racine.reel(home, v)
            v in setOf("/", "/home", "/etc", "/bin", "/usr", "/usr/bin", "/tmp", "/var", "/var/log") ->
                File(Racine.dossier(home), v.removePrefix("/"))
            else -> return null
        }
        return f.takeIf { accessible(it) }
    }

    private val piecesSimulees = listOf("jeu","crypte","crypte/messages","robots/robot",
        "sommet/ctf","sommet/ctf/eboulis","sommet/ctf/eboulis/une pierre creuse","sommet/ctf/eboulis/vieux sac",
        "sommet/eboulis","sommet/eboulis/nord","sommet/eboulis/sud","sommet/eboulis/grotte","sommet/eboulis/grotte/profond",
        "sommet/coffre","sommet/.refuge_du_pic","sommet/tas",
        "machines/ferme","machines/ferme/disque_2","machines/ferme/loin","machines/.engrenage_secret","machines/engrenages",
        "controle/entrepot","controle/.salle_des_fusibles",
        "guilde/graines","guilde/.grotte_de_la_cascade","guilde/.grotte_de_la_cascade/fond",
        "guilde/petit_projet","guilde/atelier","guilde/fabrique","guilde/vieux_pc",
        "guilde/code_du_jeu","guilde/code_du_jeu/pc","guilde/code_du_jeu/pc/tg",
        "guilde/contribution","guilde/contribution/langues","guilde/contribution/.origine",
        "temps/album","temps/grimoire","temps/empreintes","temps/copie_de_mon_ami",
        "observatoire/missions","observatoire/secrets","observatoire/chantier","observatoire/chantier/.avant",
        "observatoire/devineur","observatoire/mots","observatoire/equipe","observatoire/equipe/copies",
        "observatoire/equipe/invitations","donnees/enclos","citadelle/bac_a_sable",
        "citadelle/boites","citadelle/boites/enumeration","citadelle/boites/enumeration/.cave_oubliee",
        "citadelle/boites/enumeration/.cave_oubliee/.plus_profond","citadelle/boites/droits","citadelle/boites/secrets",
        "citadelle/tresor","citadelle/parchemins","forge/cabane","forge/village",
        "forge/site","forge/multimedia","forge/mon_jeu","forge/mon_jeu/donjon") +
        (1..3).map { "forge/mon_jeu/donjon/salle_$it" } +
        (1..10).map { "forge/village/cabane_$it" }
    private fun reserve(rel: String?) = piecesSimulees.any { rel == it || rel?.startsWith("$it/") == true }
    fun pieceVirtuelle(f: File) = piecesSimulees.any { piece ->
        f == File(terrain,piece) && (if (piece.startsWith("forge/") || piece.startsWith("temps/")) modeJeu(piece)?.startsWith("d") == true
            else if (piece == "sommet/coffre") "sommet/fragile.sh" in documentsJeu()
            else documentsJeu().any { (k,v) -> v != null && k.startsWith("$piece/") })
    }
    fun existe(arg: String): Boolean {
        val f = cible(arg) ?: return false
        val rel = f.relativeToOrNull(terrain)?.path
        val docs = documentsJeu()
        if (rel in docs) return docs[rel] != null
        if (reserve(rel) || rel?.startsWith("sommet/") == true || rel?.startsWith("machines/") == true) return pieceVirtuelle(f)
        return f.exists()
    }

    /** Même vue pour ls, Tab et l'observatoire. Ne pas énumérer le foyer privé. */
    fun elements(arg: String = "."): List<File> {
        val base = cible(arg) ?: return emptyList()
        if (base == home) return listOf(terrain).filter { visible(it) && it.isDirectory }
        val docs = documentsJeu()
        val rel = base.relativeToOrNull(terrain)?.path
        val virtuels = docs.filterKeys { it.substringBeforeLast('/') == rel }
        val ajouts = virtuels.filterValues { it != null }.keys.map { File(terrain,it) }.toMutableList()
        for (piece in piecesSimulees) {
            val enfant = File(terrain,piece)
            if (base == enfant.parentFile && pieceVirtuelle(enfant)) ajouts.add(enfant)
        }
        if (reserve(rel) || rel == "forge" || rel == "sommet" || rel == "machines" || rel == "controle" || rel == "guilde" || rel == "temps" || rel == "observatoire" || rel == "ondes" || rel == "robots" || rel == "citadelle") return ajouts.sortedBy { it.name }
        if (!base.isDirectory) return emptyList()
        val reels = base.listFiles().orEmpty().asSequence().filter { it.name != COFFRE && it.name != PROTECTION && visible(it) && nom.matches(it.name) }
            .filter { it.relativeTo(terrain).path !in virtuels && !reserve(it.relativeTo(terrain).path) }
            .filter { it.isDirectory || it.isFile }.take(512).toList()
        return (reels + ajouts).sortedBy { it.name }
    }

    var documentsJeu: () -> Map<String,String?> = { emptyMap() }
    var modeJeu: (String) -> String? = { null }
    var documentsPoste: () -> Map<String,String?> = { emptyMap() }
    var documentsPort: () -> Map<String,String> = { emptyMap() }
    var quai = false
    /** Exercices fermés du parcours. Aucun découpage de tuyau ou d'URL à exécuter. */
    private fun atelier(ligne: String): String {
        val ici = dossier
        val biblio = File(terrain, "bibliotheque")
        val port = File(terrain, "port")
        val nid = File(terrain,"nid")
        fun lieu(d: File) = d == ici && visible(d)
        fun lire(f: File): String? {
            if (!visible(f) || !Files.isRegularFile(f.toPath(), NOFOLLOW_LINKS) || f.length() > 16384) return null
            return Files.newInputStream(f.toPath(), READ, NOFOLLOW_LINKS).bufferedReader().use { it.readText() }
        }
        fun ecrire(f: File, contenu: String, suite: Boolean = false): String {
            if (!visible(f) || f.parentFile?.isDirectory != true) return refus()
            if (f.exists()) {
                val ancien = lire(f) ?: return refus()
                if (!suite) return if (ancien == contenu) "✓" else refus()
                if (ancien.length + contenu.length > 4096) return refus()
                Files.newOutputStream(f.toPath(), java.nio.file.StandardOpenOption.APPEND, NOFOLLOW_LINKS)
                    .use { it.write(contenu.toByteArray()) }
            } else Files.write(f.toPath(), contenu.toByteArray(), java.nio.file.StandardOpenOption.CREATE_NEW)
            return "✓"
        }
        fun deplacer(f: File, destination: File): String {
            if (!visible(f) || !visible(destination) || !f.exists() || destination.exists()) return refus()
            Files.move(f.toPath(), destination.toPath())
            return "✓"
        }
        // Le jeu garde les objets retirés dans le terrain de cette partie, hors de la vue du terminal.
        fun ranger(f: File): String {
            if (!visible(f) || !f.exists()) return refus()
            val coffre = File(terrain, COFFRE)
            if (!visible(coffre) || (!coffre.isDirectory && !coffre.mkdir())) return refus()
            val place = (1..64).map { File(coffre, "${f.name}-$it") }.firstOrNull { !it.exists() } ?: return refus()
            return deplacer(f, place)
        }
        val repas = File(nid, "repas.txt")
        val livre = File(biblio, LIVRE)
        val courses = File(biblio, "courses.txt")
        val protegee = File(terrain, PROTECTION)
        val simulation = if (Langue.courante=="fr") "[Simulation]" else "[Offline simulation]"
        when (ligne) {
            "rmdir debarras" -> {
                if (!lieu(terrain) && !lieu(nid)) return refus()
                val d = File(ici, "debarras")
                if (!visible(d) || d.list()?.isEmpty() != true) return refus()
                return ranger(d)
            }
            "rm -r vieille_cabane" -> {
                val d = File(terrain,"vieille_cabane")
                if (!lieu(terrain) || !visible(d)) return refus()
                val objets = d.listFiles() ?: return refus()
                if (objets.any { it.name !in setOf("planche_1.txt","planche_2.txt") || !visible(it) || !it.isFile }) return refus()
                return ranger(d)
            }
            "echo pomme > nid/repas.txt" -> return if (lieu(terrain) && !protegee.exists()) ecrire(repas,"pomme\n") else refus()
            "grep pomme nid/repas.txt" -> {
                if (!lieu(terrain) && !lieu(biblio)) return refus()
                return lire(repas)?.lineSequence()?.firstOrNull { "pomme" in it } ?: refus()
            }
            "ls -R" -> {
                if (!lieu(File(terrain,"grenier"))) return refus()
                return listOf(".", "fouillis", "fouillis/carton", "fouillis/malle").flatMap { rel ->
                    elements(rel).map { "$rel/${it.name}" }
                }.joinToString("\n")
            }
            "mv fouillis/ours_en_peluche.txt ../nid/" -> {
                if (!lieu(File(terrain,"grenier"))) return refus()
                val ours = File(ici,"fouillis/ours_en_peluche.txt")
                if (lire(ours)==null) return refus()
                return deplacer(ours,File(nid,ours.name))
            }
            "cp nid/repas.txt nid/secours.txt" -> return if (lieu(terrain)) ecrire(File(nid,"secours.txt"), lire(repas) ?: return refus()) else refus()
            "mv nid/secours.txt reserve.txt" -> {
                val f = File(nid,"secours.txt")
                if (!lieu(terrain) || lire(f)==null) return refus()
                return deplacer(f,File(terrain,"reserve.txt"))
            }
            "rm reserve.txt" -> {
                val f = File(terrain,"reserve.txt")
                if (!lieu(terrain) || lire(f)==null) return refus()
                return ranger(f)
            }
            "id" -> return "$simulation uid=1000(${Racine.NOM}) gid=1000(camp)"
            "chmod 444 nid/repas.txt" -> {
                if (!lieu(terrain) || lire(repas)==null) return refus()
                return ecrire(protegee,"444")
            }
            "echo poire >> nid/repas.txt" -> {
                if (!lieu(terrain) || !visible(protegee) || !visible(repas) || !repas.isFile ||
                    (!protegee.isFile && repas.canWrite())) return refus()
                code = 1 // refus attendu par la leçon du cadenas
                return if (Langue.courante=="fr") "🔒 Lecture seule. Ton repas est resté intact." else "🔒 Read only. Your meal is safe."
            }
            "cat /etc/hostname", "hostname" -> return "terminaworld"
            "cat /etc/hosts" -> return "127.0.0.1 localhost\n::1 localhost"
            "ls -l /etc/hostname" -> return "-r--r--r--  terminaworld  hostname"
        }
        if (lieu(biblio)) {
            when (ligne) {
                "find . -name \"*abysses*\"" -> return if (lire(livre)!=null) "./$LIVRE" else refus()
                "grep -rn TRESOR ." -> return lire(livre)?.lines()?.mapIndexedNotNull { i, l ->
                    if ("TRESOR" in l) "$LIVRE:${i+1}:$l" else null
                }?.joinToString("\n")?.ifEmpty { null } ?: refus()
                "head -n 3 $LIVRE" -> return lire(livre)?.lineSequence()?.take(3)?.joinToString("\n") ?: refus()
                "wc -l $LIVRE" -> return lire(livre)?.count { it=='\n' }?.toString() ?: refus()
                "cat $LIVRE | grep Abyssor" -> return lire(livre)?.lines()?.filter { "Abyssor" in it }?.joinToString("\n")?.ifEmpty { null } ?: refus()
                "ls | wc -l" -> return elements().count { !it.name.startsWith(".") }.toString()
                "echo banane > courses.txt" -> return ecrire(courses,"banane\n")
                "echo pomme >> courses.txt" -> return ecrire(courses,"pomme\n",true)
                "echo cerise >> courses.txt" -> return ecrire(courses,"cerise\n",true)
                "sort courses.txt", "sort courses.txt > triee.txt" -> {
                    val tri = (lire(courses) ?: return refus()).lines().filter { it.isNotEmpty() }.sorted().joinToString("\n")
                    return if ('>' in ligne) ecrire(File(ici,"triee.txt"),tri+"\n") else tri
                }
                "cat courses.txt | grep pomme" -> return lire(courses)?.lines()?.firstOrNull { "pomme" in it } ?: refus()
            }
        }
        if (ligne == "ifconfig" && lieu(File(terrain, "tour"))) return "$simulation\nlo   127.0.0.1"
        if (!lieu(port)) return refus()
        val page = File(port,"quai/index.html")
        val reponse = when (ligne) {
            "ifconfig" -> "lo   127.0.0.1"
            "ping -c 3 localhost", "ping -c 3 127.0.0.1" -> "127.0.0.1  ✓ 1/3  ✓ 2/3  ✓ 3/3"
            "nslookup localhost" -> "localhost → 127.0.0.1"
            "grep feu annuaire.txt" -> return lire(File(port,"annuaire.txt"))?.lines()?.firstOrNull { "feu" in it } ?: refus()
            "curl -I $PHARE/" -> "HTTP/1.1 200 OK"
            "curl -I $PHARE/volcan_perdu" -> "HTTP/1.1 404 Not Found"
            "curl -s $PHARE/eau | head -n 3" -> "eau.terminaworld\n" + t("port.page.eau").lines().take(2).joinToString("\n")
            "curl -o colis.html $PHARE/feu" -> return ecrire(File(port,"colis.html"),"feu.terminaworld\n"+t("port.page.feu")+"\n")
            "port teleporteur" -> t("port.meuble.teleporteur")
            "echo \"Bienvenue sur mon quai\" > quai/index.html" -> return ecrire(page,"Bienvenue sur mon quai\n")
            "serveur 8000" -> { quai = true; "localhost:8000 ✓" }
            "serveur stop" -> { quai = false; "localhost:8000 ■" }
            "curl http://localhost:8000" -> if (quai) lire(page) ?: return refus() else return refus()
            else -> return refus()
        }
        return "$simulation\n$reponse"
    }

    private fun refus(): String {
        code = 126
        return aide()
    }

    fun executer(brute: String): String {
        if (!exercice(brute) || !accessible(dossier)) return refus()
        val mots = brute.trim().split(Regex(" +"))
        val cmd = mots.first()
        code = 0
        interrompu = false
        actif = true
        try {
            if (brute.trim() in modeles) return atelier(brute.trim())
            if (cmd == "pwd") return virtuel()
            if (cmd == "whoami") return Racine.NOM
            if (cmd == "echo") return brute.trim().substringAfter(' ', "")
            val args = mots.drop(1)
            val arg = if (cmd == "ls") args.firstOrNull { it !in options } ?: "." else args.firstOrNull().orEmpty()
            val trajet = trajets[brute.trim()]
            val f = if (trajet == null) cible(arg) ?: return refus() else {
                if (dossier != File(terrain,"temps/"+trajet.first)) return refus()
                File(terrain,"temps/"+trajet.second).takeIf { visible(it) && pieceVirtuelle(it) } ?: return refus()
            }
            val poste = documentsPoste() + documentsJeu()
            val rel = f.relativeToOrNull(terrain)?.path
            if (rel in poste) {
                val contenu = poste[rel] ?: return refus()
                return when (cmd) {
                    "ls" -> if (args.any { it in options && 'l' in it })
                        (modeJeu(rel!!) ?: "-rw-------") + "  " + f.name else f.name
                    "cat" -> if (rel == "citadelle/lettre.enc" || f.name.endsWith(".bin") || f.name == "photo_exemple.jpg" || f.name == "sauvegarde.tar.gz") refus() else contenu
                    else -> refus()
                }
            }
            if (rel?.startsWith("ondes/") == true) return refus()
            if (rel?.startsWith("sommet/") == true || rel?.startsWith("machines/") == true || rel?.startsWith("controle/") == true || rel?.startsWith("guilde/") == true || rel?.startsWith("temps/") == true || rel?.startsWith("observatoire/") == true || rel?.startsWith("robots/") == true || rel?.startsWith("forge/") == true || rel?.startsWith("citadelle/") == true) {
                if (!pieceVirtuelle(f)) return refus()
            }
            if (reserve(rel) && (cmd !in setOf("cd","ls") || !pieceVirtuelle(f))) return refus()
            val port = File(terrain,"port")
            if (f.parentFile == port && f.name in setOf("couches.txt","carnet_de_bord.txt")) {
                val contenu = documentsPort()[f.name] ?: return refus()
                return when (cmd) {
                    "cat" -> contenu
                    "ls" -> f.name
                    else -> refus()
                }
            }
            if (cmd == "cd") {
                if (!pieceVirtuelle(f) && !f.isDirectory) { code = 1; return t("mini.cd_introuvable", "cible" to arg) }
                precedent = dossier
                dossier = f
                return if (arg == "-") virtuel() else ""
            }
            if (cmd == "ls") {
                if (!pieceVirtuelle(f) && !f.isDirectory) return if (f.isFile) f.name else refus()
                val caches = args.any { it in options && it.contains('a', true) }
                val long = args.any { it in options && 'l' in it }
                val virtuels = poste.filterKeys { it.substringBeforeLast('/') == rel }
                val entrees = if (virtuels.isNotEmpty()) {
                    (elements(arg).filter { it.relativeTo(terrain).path !in virtuels } +
                        virtuels.filterValues { it != null }.keys.map { File(terrain,it) }).sortedBy { it.name }
                } else if (f != port) elements(arg) else {
                    val virtuels = documentsPort()
                    (elements(arg).filter { it.name !in virtuels } + virtuels.keys.map { File(port,it) }).sortedBy { it.name }
                }
                return entrees.filter { caches || !it.name.startsWith(".") }.joinToString("\n") {
                    when {
                        !long -> it.name
                        pieceVirtuelle(it) -> (if (zoneVirtuelle(it)) modeJeu(it.relativeTo(terrain).path) ?: "drwx------" else "drwx------") + "  " + it.name
                        (it.relativeToOrNull(terrain)?.path !in virtuels && it.isDirectory) -> "drwx------  " + it.name
                        it == File(terrain,"nid/repas.txt") && lectureSeule(terrain) -> "-r--r--r--  " + it.name
                        else -> (modeJeu(it.relativeToOrNull(terrain)?.path.orEmpty()) ?: "-rw-------") + "  " + it.name
                    }
                }
            }
            if ((f == terrain && cmd != "mkdir") || !f.toPath().startsWith(terrain.toPath())) return refus()
            when (cmd) {
                "mkdir" -> if (!f.mkdir()) return refus()
                "touch" -> if (!f.createNewFile() && !f.isFile) return refus()
                "cat" -> {
                    if (!Files.isRegularFile(f.toPath(), NOFOLLOW_LINKS)) return refus()
                    val buf = ByteArray(16384)
                    val n = Files.newInputStream(f.toPath(), READ, NOFOLLOW_LINKS).use { it.read(buf) }
                    return String(buf, 0, n.coerceAtLeast(0), Charsets.UTF_8)
                        .filter { it == '\n' || it == '\t' || !it.isISOControl() }
                }
                else -> return refus()
            }
            return ""
        } catch (_: java.io.IOException) { return refus() }
          catch (_: SecurityException) { return refus() }
          catch (_: UnsupportedOperationException) { return refus() }
        finally { actif = false }
    }
}

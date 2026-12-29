/*
 * Test JVM du Poste de Contrôle (phase 5) sur Android, portage de pc/outils/test_controle.py :
 *   1. les vecteurs communs donnees/controle/vecteurs.json (les caisses et la plus lourde, les pourcentages et les jauges,
 *      le PATH, le carnet de bord et ses alertes, les réveils cron — champs, équivalences, prochaine sonnerie —, les
 *      familles mélangées comme random.shuffle de Python, la distribution, l'équipage, la vague et ses numéros simulés,
 *      le tableau de bord de la vue déployée) : EXACTEMENT les mêmes résultats qu'en Python ;
 *   2. l'arbre du Carrefour : le Poste s'ouvre après les niveaux 0 à 6 (annoncé une fois), meublé ;
 *   3. la traversée ct0 → ct7 comme dans l'appli (tâches de fond, alias, journalctl, crontab, paquets, services et
 *      /etc/passwd racontés ; la vague SIMULÉE : controle ps, kill PID intercepté) ; le veilleur protégé
 *      (refus sans mutation) ; l'exploit « la vague » ; le pupitre ; rien hors du terrain ;
 *   4. les variantes réservées, le dessin (tableau, jauges, poste de repli) sur une toile d'essai ; la vue déployée.
 *   kotlinc -cp <imitations>:<appli.jar> tests/jvm/Controle.kt -d ctl.jar
 *   java -cp <imitations>:<appli.jar>:ctl.jar:kotlin-stdlib.jar ControleKt app/src/main/assets
 */
import fr.terminagotchi.DocumentsJeu
import fr.terminagotchi.Maison
import fr.terminagotchi.PosteSimule
import fr.terminagotchi.Commandes
import fr.terminagotchi.Controle
import fr.terminagotchi.ControleDessin
import fr.terminagotchi.Deploie
import fr.terminagotchi.Histoire
import fr.terminagotchi.Jeu
import fr.terminagotchi.Langue
import fr.terminagotchi.Quetes
import fr.terminagotchi.Recompenses
import fr.terminagotchi.Shell
import fr.terminagotchi.Toile
import fr.terminagotchi.Tour
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

class ActifsCt(private val dir: File) : android.content.res.AssetManager() {
    override fun open(f: String): java.io.InputStream = File(dir, f).inputStream()
}

class AppareilCt(private val d: File, private val a: File) : android.app.Activity() {
    override fun getFilesDir(): File = d
    override fun getAssets(): android.content.res.AssetManager = ActifsCt(a)
    override fun getApplicationContext(): android.content.Context = this
}

class ToileCt : Toile {
    var n = 0
    val textes = mutableListOf<String>()
    override fun rect(x: Float, y: Float, w: Float, h: Float, c: Int) { n++ }
    override fun rrect(x: Float, y: Float, w: Float, h: Float, r: Float, fond: Int?, bord: Int?, ep: Float) { n++ }
    override fun ellipse(cx: Float, cy: Float, rx: Float, ry: Float, c: Int) { n++ }
    override fun cercle(cx: Float, cy: Float, r: Float, c: Int, ep: Float) { n++ }
    override fun ligne(x1: Float, y1: Float, x2: Float, y2: Float, c: Int, ep: Float, plein: Float, vide: Float, dec: Float) { n++ }
    override fun poly(xs: FloatArray, ys: FloatArray, c: Int) { n++ }
    override fun texte(s: String, x: Float, y: Float, taille: Float, c: Int, gras: Boolean, ancre: Char, mono: Boolean) { n++; textes.add(s) }
    override fun mesure(s: String, taille: Float, gras: Boolean, mono: Boolean) = s.length * taille * 0.6f
    override fun lueur(cx: Float, cy: Float, r: Float, c: Int) { n++ }
    override fun cadre(c: fr.terminagotchi.Poses.Cadre, ax: Float, ay: Float, e: Float, miroir: Boolean, lisse: Boolean, sx: Float, sy: Float, rot: Float, alpha: Float) { n++ }
    override fun photo(nom: String, x: Float, y: Float, w: Float, h: Float, r: Float) { n++ }
}

var okCt = 0
var koCt = 0
fun verifierCt(c: Boolean, m: String) {
    if (c) okCt++ else koCt++
    println((if (c) "  ✔ " else "  ✖ ") + m)
}

lateinit var jeuCt: Jeu
lateinit var shellCt: Shell
lateinit var cmdCt: Commandes

fun lstCt(a: JSONArray?): List<String> = if (a == null) emptyList() else (0 until a.length()).map { a.get(it).toString() }
fun objetsCt(a: JSONArray): List<JSONObject> = (0 until a.length()).map { a.getJSONObject(it) }

private var suspendueCt = false

fun tapeCt(cmd: String): String {
    Maison.placer(jeuCt, shellCt.dossier)
    val interne = cmdCt.executer(cmd)
    val sortie = interne?.texte?.removePrefix("Simulation • Termina\n") ?: shellCt.executer(cmd)
    suspendueCt = interne?.sansTour == true || sortie.startsWith("🔒")
    if (!suspendueCt) Tour.apresCommande(jeuCt, cmd, false, false, false, shellCt.dossier, interne?.code ?: shellCt.code)
    return sortie
}

fun lecCt(): Pair<String?, Int> = Histoire.leconCourante(jeuCt)?.id to jeuCt.etape

fun fichiersHorsCt(racine: File, terrain: File): Set<String> = racine.walkTopDown().onEnter { it.canonicalPath != terrain.canonicalPath }
    .filter { it.isFile }.map { it.canonicalPath }.toSet()

fun main(args: Array<String>) {
    val assets = File(args[0])
    val depot = File(args.getOrNull(1) ?: ".")
    val dossier = File(System.getProperty("java.io.tmpdir"), "tg_ct_" + System.nanoTime()).apply { mkdirs() }
    val app = AppareilCt(dossier, assets)
    Langue.init(app)
    Langue.definir("fr")
    jeuCt = Jeu(app)
    jeuCt.changerLangue("fr")
    jeuCt.nom = "Pixel"
    shellCt = Shell(jeuCt.home)
    shellCt.documentsPoste = { PosteSimule.documents(jeuCt) }
    shellCt.documentsJeu = { DocumentsJeu.documents(jeuCt) }
    shellCt.modeJeu = { DocumentsJeu.mode(jeuCt, it) }
    cmdCt = Commandes(app, jeuCt, { shellCt.dossier })
    jeuCt.module("explo").put("ouverte", true)
    jeuCt.terrain.mkdirs()

    println("1. Les vecteurs communs (Python ↔ Kotlin)")
    val v = JSONObject(File(depot, "donnees/controle/vecteurs.json").readText())
    var ko = 0
    fun sha(b: ByteArray) = MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }
    for (x in objetsCt(v.getJSONArray("parties"))) {
        val g = x.getString("graine")
        val ca = (0 until x.getJSONArray("caisses").length()).map { x.getJSONArray("caisses").getJSONArray(it).let { a -> a.getString(0) to a.getInt(1) } }
        if (Controle.caisses(g) != ca || Controle.caisseLourde(g) != x.getString("lourde")) { ko++; println("    caisses $g → ${Controle.caisses(g)}") }
        if (sha(Controle.caisseOctets(g, Controle.caisseLourde(g))) != x.getString("sha_lourde")) { ko++; println("    octets $g") }
        if (Controle.journalLignes(g) != lstCt(x.getJSONArray("journal")) || Controle.nbAlertes(g) != x.getInt("alertes")) { ko++; println("    journal $g → ${Controle.journalLignes(g).take(3)}") }
        if (Controle.cronSituation(g).optString("id") != x.getString("cron")) { ko++; println("    cron $g") }
        val fa = (0 until x.getJSONArray("familles").length()).map { lstCt(x.getJSONArray("familles").getJSONArray(it)) }
        if (Controle.famillesCartes(g).map { listOf("${it.n}", it.id, it.rep) } != fa) { ko++; println("    familles $g → ${Controle.famillesCartes(g).map { it.id }}") }
        val co = (0 until x.getJSONArray("colis").length()).map { x.getJSONArray("colis").getJSONArray(it).let { c -> c.getString(0) to lstCt(c.getJSONArray(1)) } }
        if (Controle.construireColis(g) != co || Controle.unOrdre(co) != lstCt(x.getJSONArray("un_ordre"))) { ko++; println("    colis $g → ${Controle.construireColis(g)}") }
        val ra = (0 until x.getJSONArray("rayons").length()).map { lstCt(x.getJSONArray("rayons").getJSONArray(it)) }
        if (Controle.rayonsCartes(g).map { listOf("${it.n}", it.id, it.rep) } != ra) { ko++; println("    rayons $g → ${Controle.rayonsCartes(g).map { it.id }}") }
        for (vg in objetsCt(x.getJSONArray("vagues"))) {
            val n = vg.getInt("n")
            val p = vg.getJSONObject("pids"); val pa = p.keys().asSequence().associateWith { p.getInt(it) }
            if (Controle.vagueSuspects(g, n) != lstCt(vg.getJSONArray("suspects")) || Controle.pidsSimules(g, n) != pa) { ko++; println("    vague $g $n → ${Controle.vagueSuspects(g, n)} ${Controle.pidsSimules(g, n)}") }
        }
    }
    verifierCt(ko == 0, "${v.getJSONArray("parties").length()} parties : caisses, la plus lourde, carnet de bord, alertes, réveil, familles, vagues")
    ko = 0
    for (x in objetsCt(v.getJSONArray("caisse_rep"))) if (Controle.caisseOk(x.getString("reponse"), x.getString("graine")) != x.getBoolean("ok")) { ko++; println("    caisse $x") }
    for (x in objetsCt(v.getJSONArray("pourcents"))) {
        val p = Controle.pourcentage(x.getLong("u"), x.getLong("t"))
        if (p != x.getInt("p") || Controle.jauge(p) != x.getString("jauge")) { ko++; println("    pourcentage $x → $p") }
    }
    for (x in objetsCt(v.getJSONArray("paths"))) if (Controle.pathOk(x.getString("reponse"), x.getString("path"), x.getBoolean("win")) != x.getBoolean("ok")) { ko++; println("    path $x") }
    verifierCt(ko == 0, "la caisse (avec ou sans .bin, le chemin), les pourcentages et les jauges, le compte du PATH")
    ko = 0
    for (x in objetsCt(v.getJSONArray("crons"))) {
        val c = Controle.cron(x.getString("ligne"))?.map { it.sorted() }
        val att = if (x.isNull("champs")) null else (0 until x.getJSONArray("champs").length()).map { i -> (0 until x.getJSONArray("champs").getJSONArray(i).length()).map { x.getJSONArray("champs").getJSONArray(i).getInt(it) } }
        if (c != att) { ko++; println("    cron ${x.getString("ligne")} → $c") }
    }
    val fmt = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm")
    for (x in objetsCt(v.getJSONArray("prochaines"))) {
        val p = Controle.prochaine(x.getString("ligne"), LocalDateTime.parse(x.getString("depuis"), fmt))?.format(fmt)
        if (p != (if (x.isNull("prochaine")) null else x.getString("prochaine"))) { ko++; println("    prochaine ${x.getString("ligne")} ${x.getString("depuis")} → $p") }
    }
    for (x in objetsCt(v.getJSONArray("pareils"))) if (Controle.cronPareil(x.getString("a"), x.getString("b")) != x.getBoolean("pareil")) { ko++; println("    pareil $x") }
    for (x in objetsCt(v.getJSONArray("cron_rep"))) if (Controle.cronOk(x.getString("reponse"), x.getString("graine")) != x.getBoolean("ok")) { ko++; println("    cron_rep $x") }
    for (x in objetsCt(v.getJSONArray("crontabs"))) {
        val l = Controle.lignesCrontab(x.getString("texte")).map { listOf(it.first, "${it.second}") }
        val att = (0 until x.getJSONArray("lignes").length()).map { x.getJSONArray("lignes").getJSONArray(it).let { a -> listOf(a.getString(0), "${a.getBoolean(1)}") } }
        if (l != att) { ko++; println("    crontab $l") }
    }
    verifierCt(ko == 0, "cron : les 5 champs, */15, 1-5, dimanche 0 = 7, les lignes fausses, la prochaine sonnerie, la réponse de la partie")
    ko = 0
    for (x in objetsCt(v.getJSONArray("quiz"))) {
        val g = x.getString("graine")
        val (bon, justes) = Controle.quizJustes(Controle.famillesCartes(g), lstCt(x.getJSONArray("rep")), "dap")
        val att = (0 until x.getJSONArray("justes").length()).map { lstCt(x.getJSONArray("justes").getJSONArray(it)) }
        if (bon != x.getBoolean("ok") || justes.map { listOf("${it.n}", it.id) } != att) { ko++; println("    quiz $x") }
    }
    for (x in objetsCt(v.getJSONArray("ordres"))) {
        val e = Controle.ordreConstruire(Controle.construireColis(x.getString("graine")), lstCt(x.getJSONArray("rep")))
        val att = lstCt(x.getJSONArray("etat"))
        if (listOf(e.first, e.second ?: "null", e.third ?: "null") != att.map { it }) { ko++; println("    ordre $x → $e") }
    }
    for (x in objetsCt(v.getJSONArray("quiz_rayons"))) {
        val g = x.getString("graine")
        val (bon, justes) = Controle.quizJustes(Controle.rayonsCartes(g), lstCt(x.getJSONArray("rep")), "pbdic")
        val att = (0 until x.getJSONArray("justes").length()).map { lstCt(x.getJSONArray("justes").getJSONArray(it)) }
        if (bon != x.getBoolean("ok") || justes.map { listOf("${it.n}", it.id) } != att) { ko++; println("    rayons $x") }
    }
    for (x in objetsCt(v.getJSONArray("distrib"))) {
        val o = x.getJSONObject("osr"); val osr = o.keys().asSequence().associateWith { o.getString(it) }
        if (Controle.osReleaseDe(x.getString("texte")) != osr || Controle.distributionOk(x.getString("reponse"), osr) != x.getBoolean("ok")) { ko++; println("    distribution ${x.getString("reponse")} $osr") }
    }
    for (x in objetsCt(v.getJSONArray("equipage"))) {
        val nom = x.getString("nom")
        val (txt, uid) = Controle.equipageAjoute(Controle.equipageTexte(), nom)
        val base = if (nom == "vigie") Controle.equipageAjoute(Controle.equipageAjoute(Controle.equipageTexte(), "mousse").first, "vigie") else txt to uid
        if (Controle.nomValide(nom) != x.getBoolean("valide") || base.first != x.getString("texte") || base.second != (if (x.isNull("uid")) null else x.getInt("uid")) ||
            Controle.nouveauxMembres(base.first) != lstCt(x.getJSONArray("nouveaux"))) { ko++; println("    équipage $nom → ${base.second}") }
    }
    for (x in objetsCt(v.getJSONArray("bilans"))) if (Controle.bilanVague(x.getJSONArray("suspects").length(), x.getBoolean("veilleur")) != x.getString("bilan")) { ko++; println("    bilan $x") }
    verifierCt(ko == 0, "les familles (d, a, p), la distribution dans /etc/os-release, l'équipage (UID suivant), le bilan d'une vague")
    ko = 0
    for (x in objetsCt(v.getJSONArray("tableau"))) {
        val k = Controle.tableauxDe(x.getString("ligne")).map { listOf(it.first, it.second) }
        val att = (0 until x.getJSONArray("tableaux").length()).map { lstCt(x.getJSONArray("tableaux").getJSONArray(it)) }
        val d = Deploie.tableaux(x.getString("ligne")).map { listOf("${it.seg}", it.cmd, it.jauge, it.sens) }
        val datt = (0 until x.getJSONArray("deploie").length()).map { lstCt(x.getJSONArray("deploie").getJSONArray(it)) }
        if (k != att || d != datt) { ko++; println("    tableau ${x.getString("ligne")} → $k / $d (attendu $att / $datt)") }
    }
    verifierCt(ko == 0, "le tableau de bord : ps, kill, free, export, journalctl, crontab, systemctl, apt install… et la vue déployée")

    println("2. L'arbre du Carrefour : quand le Poste s'ouvre")
    val h = Histoire.h(jeuCt)
    verifierCt(!Histoire.ouvert(jeuCt, "controle"), "fermé au début : il manque ${Controle.manque(jeuCt)}")
    val faits = h.getJSONArray("faits")
    for (c in listOf("reveil", "nid", "bibliotheque", "cave")) for (l in Histoire.PAR_CHAP[c]!!.lecons) faits.put(l)
    for (c in listOf("reveil", "nid", "bibliotheque", "cave")) h.getJSONArray("ailes").put(c)
    h.put("mondes_annonces", JSONArray(listOf("port", "citadelle", "crypte", "machinerie", "ondes", "guilde", "observatoire", "donnees", "forge", "robots", "temps")))
    h.put("annonce_attente", true)
    Histoire.tick(jeuCt, "ls", false, jeuCt.home, 0)
    verifierCt(Histoire.ouvert(jeuCt, "controle") && "controle" in lstCt(h.optJSONArray("mondes_annonces")) && !Controle.annonce(jeuCt),
        "les niveaux 0 à 6 faits : le Poste s'ouvre, annoncé une seule fois")
    val D = File(jeuCt.terrain, "controle")
    Histoire.tick(jeuCt, "ls", false, jeuCt.home, 0)
    fun lire(rel: String) = Controle.documents(jeuCt)["controle/$rel"]
    verifierCt(listOf("consignes_du_poste.txt", "sac_a_dos.sh", "reveils.crontab", "equipage.txt", "Containerfile")
        .all { !lire(it).isNullOrBlank() },
        "le Poste est meublé dans la partie")

    println("3. La traversée du Poste sur le téléphone")
    val avantFichiers = fichiersHorsCt(jeuCt.home, jeuCt.terrain)
    jeuCt.xp = 10 * 30 * 30
    tapeCt("cd ~/terrain_terminagotchi/controle")
    verifierCt(lecCt() == ("ct0" to 1), "entrer dans le Poste choisit le monde : ${lecCt()}")
    val gr = Histoire.graine(jeuCt)
    val cron = Controle.cronSituation(gr).getString("rep")
    val ordre = Controle.unOrdre(Controle.construireColis(gr))
    val reponses = mapOf(
        "controle entrepot ?" to "controle entrepot " + Controle.caisseLourde(gr),
        "controle path ?" to "controle path " + Controle.dossiersPath(PosteSimule.PATH).size,
        "controle alertes ?" to "controle alertes " + Controle.nbAlertes(gr),
        "controle cron \"? ? ? ? ?\"" to "controle cron \"$cron\"",
        "controle distribution ?" to "controle distribution android",
        "controle familles ? ? ? ? ?" to "controle familles " + Controle.famillesCartes(gr).joinToString(" ") { it.rep },
        "controle useradd ?" to "controle useradd lea",
        "controle construire ? ? ? ?" to "controle construire " + ordre.joinToString(" "),
        "controle rayons ? ? ? ? ?" to "controle rayons " + Controle.rayonsCartes(gr).joinToString(" ") { it.rep }
    )
    fun refuser(c: String) {
        val avant = lecCt()
        val documents = Controle.documents(jeuCt)
        val vivants = Controle.vivants(jeuCt)
        val texte = tapeCt(c)
        verifierCt(suspendueCt && texte.isNotBlank() && lecCt() == avant &&
            documents == Controle.documents(jeuCt) && vivants == Controle.vivants(jeuCt), "refus sans mutation · $c")
    }
    val sorties = mutableMapOf<String,String>()
    fun valider(c: String): String {
        val avant = lecCt()
        val s = tapeCt(c)
        check(!suspendueCt) { "Commande attendue refusée à $avant · $c · $s" }
        sorties[c] = s
        return s
    }
    val chapitres = (0..6).map { "ct$it" } + listOf("ct8", "ct7")
    for (id in chapitres) {
        for ((i,e) in Histoire.etapes(jeuCt, id).withIndex()) {
            if (id == "ct0" && i == 0) continue
            check(lecCt() == (id to i)) { "Étape attendue $id.$i, obtenue " + lecCt() }
            when (e.cmd) {
                "controle entrepot ?" -> refuser("controle entrepot " + Controle.caisses(gr).minBy { it.second }.first)
                "controle alertes ?" -> refuser("controle alertes 99")
                "controle cron \"? ? ? ? ?\"" -> {
                    refuser("crontab -l")
                    refuser("controle cron \"0 1 * * *\"")
                }
                "controle distribution ?" -> refuser("controle distribution fedora")
                "controle useradd ?" -> {
                    refuser("useradd lea")
                    refuser("controle useradd Lea")
                }
                "controle construire ? ? ? ?" -> refuser("controle construire " + ordre.reversed().joinToString(" "))
                "controle rayons ? ? ? ? ?" -> refuser("controle rayons p p p p p")
                "kill ?" -> {
                    val suspects = Controle.suspectsVivants(jeuCt)
                    val veilleur = Controle.vivants(jeuCt).single { it.second == Controle.VEILLEUR }
                    check(suspects.size == 3)
                    refuser("kill " + veilleur.first)
                    refuser("kill 1")
                    refuser("kill " + (2000..8999).first { pid -> Controle.vivants(jeuCt).none { it.first == pid } })
                    refuser("kill " + suspects.joinToString(" ") { it.first.toString() })
                    refuser("controle tableau")
                    for ((n, cible) in suspects.withIndex()) {
                        val sortie = valider("kill " + cible.first)
                        verifierCt(cible.second in sortie && Controle.suspectsVivants(jeuCt) == suspects.drop(n + 1) &&
                            Controle.veilleurVivant(jeuCt), "un seul suspect virtuel arrêté, veilleur préservé")
                        if (n == 0) refuser("kill " + cible.first)
                    }
                    continue
                }
            }
            val cmd = reponses[e.cmd] ?: e.cmd
            check('?' !in cmd) { "Réponse manquante · $cmd" }
            val s = valider(cmd)
            check(lecCt() != (id to i)) { "Pas de progression à $id.$i · $cmd · $s" }
        }
    }
    verifierCt(Histoire.fini(jeuCt, "controle"), "le Poste est traversé jusqu'au bout (ct0 → ct6, ct8, ct7)")
    val caissesAttendues = Controle.caisses(gr)
    verifierCt(caissesAttendues.size == 4 && sorties["du -sh entrepot/*"] ==
        caissesAttendues.joinToString("\n") { (nom, k) -> "$k K  entrepot/$nom.bin" },
        "les quatre caisses fictives et leurs poids sont affichés par du")
    verifierCt(sorties["echo $$"] == "42" && sorties["echo \$PATH | tr ':' '\\n'"] == PosteSimule.PATH.replace(':','\n'),
        "identité et PATH du poste fictif")
    verifierCt("Android" in sorties.getValue("controle distribution android") &&
        sorties.getValue("getprop ro.build.version.release").startsWith("16"), "version Android simulée")
    verifierCt("lea:x:1001:1001::/home/lea:/bin/bash" in lire("equipage.txt").orEmpty(), "lea prend l'UID fictif 1001")
    verifierCt(Controle.veilleurVivant(jeuCt) && Controle.dansRegistre(jeuCt, "tableau", "gagne"),
        "le veilleur est resté en poste pendant la vague")
    verifierCt(lire("carnet_de_bord.log").orEmpty().trimEnd().lines().size == Controle.journalLignes(gr).size + 4,
        "les trois alertes et la présence du veilleur complètent le journal")
    val ex = Recompenses.etat(jeuCt).getJSONObject("exploits").keys().asSequence().toList()
    verifierCt("controle.vague" in ex, "l'exploit « la vague » ($ex)")
    verifierCt("pupitre" in lstCt(Quetes.q(jeuCt).optJSONArray("objets")), "récompense du monde : un pupitre à voyants")
    verifierCt(lire("reveils.crontab") == Controle.reveilsTexte() + "*/15 * * * * echo RONDE >> ronde.log\n" &&
        lire("ronde.log") == null && D.walkTopDown().none { it.isFile }, "ronde inscrite dans le profil sans exécution ni fichier réel")
    val nouveaux = fichiersHorsCt(jeuCt.home, jeuCt.terrain) - avantFichiers
    verifierCt(nouveaux.isEmpty(), "rien d'écrit hors du terrain (${nouveaux.take(3)})")
    val cmds = Controle.lecons(jeuCt).values.flatMap { it.etapes }.joinToString(" ") { it.cmd }
    verifierCt("sudo" !in cmds && !Regex("(dnf|apt|pm)\\s+install|systemctl\\s+(start|stop|restart)|crontab\\s+-e").containsMatchIn(cmds),
        "aucune étape n'utilise sudo, n'installe, n'arrête un service ni ne pose un vrai cron")

    println("4. Les variantes réservées, le dessin, la vue déployée")
    val j2 = Jeu(AppareilCt(File(dossier, "j2").apply { mkdirs() }, assets))
    verifierCt(Recompenses.reservee(j2, "mecanique", "ressortine") && Recompenses.reservee(j2, "neon", "parasouris") &&
        Recompenses.reservee(j2, "montagne", "pavegarde") && !Recompenses.reservee(jeuCt, "mecanique", "ressortine") && Recompenses.faveur(jeuCt) != null,
        "les variantes réservées au Poste (ressortine mécanique, parasouris néon, pavegarde montagne) : avant l'exploit non, après oui")
    val tl = ToileCt()
    ControleDessin.tableau(tl, Deploie.Tableau(0, "ps", "habitants", "lit"), 0.4, 0f, 0f, 400f, 96f, 1f)
    ControleDessin.tableau(tl, Deploie.Tableau(0, "kill", "habitants", "arrete"), 0.2, 0f, 0f, 400f, 96f, 1f)
    ControleDessin.tableau(tl, Deploie.Tableau(0, "sudo", "services", "change"), 0.1, 0f, 0f, 400f, 60f, 1f)
    ControleDessin.jauges(tl, listOf("mémoire" to 35, "disque" to 92), 0f, 0f, 300f, 100f, 1f)
    ControleDessin.poste(tl, 0.7, 0f, 0f, 400f, 225f, 1f)
    verifierCt(tl.n > 40 && tl.textes.any { "les habitants" in it } && tl.textes.any { "92 %" == it } && tl.textes.any { "⏰" == it },
        "le dessin : tableau de bord (lire, arrêter, changer), jauges, poste de repli (${tl.n} traits)")
    val vue = Deploie.vue("ps aux | grep fictif")!!
    verifierCt(vue.tableauDe(vue.blocs[0])?.jauge == "habitants" && vue.tableauDe(vue.blocs[0])?.sens == "lit",
        "la vue déployée sait que ps lit les habitants")

    println("\n$okCt réussis, $koCt échoués")
    kotlin.system.exitProcess(if (koCt == 0) 0 else 1)
}

/*
 * Test JVM du Sommet (phase 5) sur Android, portage de pc/outils/test_sommet.py :
 *   1. les vecteurs communs donnees/sommet/vecteurs.json : le journal et ses réponses (14 langues), l'éboulis, la
 *      boussole, le CTF, les TEXTES EXACTS des scripts (bash et sh, 14 langues), le défi du jour, la cordée ;
 *   2. l'ouverture : 3 mondes au palier 3 (un monde ajouté plus tard compte), annoncée une fois, meublée ;
 *   3. le parcours simulé som0 → som7 et la reprise des documents depuis le profil JSON, sans shell externe ;
 *   4. le dessin (cordée, refuge de repli) sur une toile d'essai.
 *   kotlinc -cp <imitations>:<appli.jar> tests/jvm/Sommet.kt -d som.jar
 *   java -cp <imitations>:<appli.jar>:som.jar:kotlin-stdlib.jar SommetKt app/src/main/assets
 */
import fr.terminagotchi.Commandes
import fr.terminagotchi.Deploie
import fr.terminagotchi.Entrainement
import fr.terminagotchi.t
import fr.terminagotchi.DocumentsJeu
import fr.terminagotchi.Maison
import fr.terminagotchi.PosteSimule
import fr.terminagotchi.Histoire
import fr.terminagotchi.Jeu
import fr.terminagotchi.Langue
import fr.terminagotchi.Programme
import fr.terminagotchi.Quetes
import fr.terminagotchi.Recompenses
import fr.terminagotchi.Shell
import fr.terminagotchi.Sommet
import fr.terminagotchi.SommetDessin
import fr.terminagotchi.Toile
import fr.terminagotchi.Tour
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class ActifsSo(private val dir: File) : android.content.res.AssetManager() {
    override fun open(f: String): java.io.InputStream = File(dir, f).inputStream()
}

class AppareilSo(private val d: File, private val a: File) : android.app.Activity() {
    override fun getFilesDir(): File = d
    override fun getAssets(): android.content.res.AssetManager = ActifsSo(a)
    override fun getApplicationContext(): android.content.Context = this
}

class ToileSo : Toile {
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

var okSo = 0
var koSo = 0
fun verifierSo(c: Boolean, m: String) {
    if (c) okSo++ else koSo++
    println((if (c) "  ✔ " else "  ✖ ") + m)
}

lateinit var jeuSo: Jeu
lateinit var shellSo: Shell
lateinit var cmdSo: Commandes

fun lstSo(a: JSONArray?): List<String> = if (a == null) emptyList() else (0 until a.length()).map { a.get(it).toString() }

private var suspendueSo = false
private var codeSo = 0

fun tapeSo(cmd: String): String {
    Maison.placer(jeuSo, shellSo.dossier)
    val interne = cmdSo.executer(cmd)
    val sortie = interne?.texte?.removePrefix("Simulation • Termina\n") ?: shellSo.executer(cmd)
    suspendueSo = interne?.sansTour == true || sortie.startsWith("🔒")
    codeSo = interne?.code ?: shellSo.code
    if (!suspendueSo) Tour.apresCommande(jeuSo, cmd, false, false, false, shellSo.dossier, codeSo)
    return sortie
}

fun lecSo(): Pair<String?, Int> = Histoire.leconCourante(jeuSo)?.id to jeuSo.etape

fun fichiersHorsSo(racine: File, terrain: File): Set<String> = racine.walkTopDown().onEnter { it.canonicalPath != terrain.canonicalPath }
    .filter { it.isFile }.map { it.canonicalPath }.toSet()

fun main(args: Array<String>) {
    val assets = File(args[0])
    val depot = File(args.getOrNull(1) ?: ".")
    val dossier = File(System.getProperty("java.io.tmpdir"), "tg_so_" + System.nanoTime()).apply { mkdirs() }
    val app = AppareilSo(dossier, assets)
    Langue.init(app)
    Langue.definir("fr")
    jeuSo = Jeu(app)
    jeuSo.changerLangue("fr")
    jeuSo.nom = "Pixel"
    shellSo = Shell(jeuSo.home)
    shellSo.documentsPoste = { PosteSimule.documents(jeuSo) }
    shellSo.documentsJeu = { DocumentsJeu.documents(jeuSo) }
    shellSo.modeJeu = { DocumentsJeu.mode(jeuSo, it) }
    cmdSo = Commandes(app, jeuSo, { shellSo.dossier })
    jeuSo.module("explo").put("ouverte", true)
    jeuSo.terrain.mkdirs()

    println("1. Les vecteurs communs (Python ↔ Kotlin)")
    val v = JSONObject(File(depot, "donnees/sommet/vecteurs.json").readText())
    var ko = 0
    // Le banc JVM transmet les clés dans l’ordre source, car son JSONObject emploie une HashMap.
    val ordre = args.getOrNull(2)?.let { JSONArray(it) }
    val parties = v.getJSONArray("parties")
    for (i in 0 until parties.length()) {
        val p = parties.getJSONObject(i)
        val g = p.getString("graine")
        Langue.definir("fr")
        val eb = Sommet.eboulis(g)
        val ebV = p.getJSONObject("eboulis")
        if (eb.keys != ebV.keys().asSequence().toSet() ||
            eb.keys.toList() != (ordre?.let { lstSo(it.getJSONObject(i).getJSONArray("eboulis")) } ?: ebV.keys().asSequence().toList()) || eb.any { (k, x) -> ebV.getJSONArray(k).let { it.getString(0) != x.first || it.getInt(1) != x.second } }) { ko++; println("    $g éboulis") }
        val pl = p.getJSONArray("plus_lourds").let { a -> (0 until a.length()).map { a.getJSONArray(it).getInt(0) to a.getJSONArray(it).getString(1) } }
        if (Sommet.plusLourds(g) != pl || Sommet.plusLourde(g) != p.getString("plus_lourde") || Sommet.totalEboulis(g) != p.getInt("total")) { ko++; println("    $g plus lourds") }
        val (cap, pas) = Sommet.mission(g)
        if (listOf(cap, "$pas") != lstSo(p.getJSONArray("mission")) || Sommet.lieu(g, cap, pas) != p.getString("lieu")) { ko++; println("    $g mission") }
        if (Sommet.fragments(g) != lstSo(p.getJSONArray("fragments")) || Sommet.drapeau(g) != p.getString("drapeau")) { ko++; println("    $g fragments") }
        val L = p.getJSONObject("langues")
        for (code in L.keys()) {
            Langue.definir(code)
            val x = L.getJSONObject(code)
            val faits = listOf(
                "journal" to (Sommet.journalTexte(g) == x.getString("journal")),
                "reponses" to (Sommet.lignesDatees(g).size == x.getInt("lignes_datees") && Sommet.dates(g) == lstSo(x.getJSONArray("dates")) &&
                    Sommet.alertes(g) == lstSo(x.getJSONArray("alertes")) && Sommet.alertesPartout(g).size == x.getInt("alertes_partout")),
                "boussole" to (Sommet.scriptBoussole(g, "bash") == x.getJSONObject("boussole").getString("bash") &&
                    Sommet.scriptBoussole(g, "sh") == x.getJSONObject("boussole").getString("sh") && Sommet.aideBoussole() == x.getString("aide_boussole")),
                "ctf" to listOf("bash", "sh").all { sh -> val c = x.getJSONObject("ctf").getJSONObject(sh)
                    Sommet.fichiersCtf(g, sh).let { f -> f.keys == c.keys().asSequence().toSet() &&
                        f.keys.toList() == (ordre?.let { lstSo(it.getJSONObject(i).getJSONObject("ctf").getJSONObject(code).getJSONArray(sh)) } ?: c.keys().asSequence().toList()) && f.all { (k, t) -> t == c.getString(k) } } },
            )
            for ((k, ok) in faits) if (!ok) { ko++; println("    $g $code : $k") }
        }
    }
    val sc = v.getJSONObject("scripts")
    for (code in sc.keys()) {
        Langue.definir(code)
        for (sh in listOf("bash", "sh")) { val s = sc.getJSONObject(code).getJSONObject(sh)
            for (nom in s.keys()) if (Sommet.script(nom, sh) != s.getString(nom)) { ko++; println("    script $code $sh $nom :\n${Sommet.script(nom, sh)}≠\n${s.getString(nom)}") } }
    }
    Langue.definir("fr")
    verifierSo(ko == 0, "${parties.length()} parties : journal (14 langues), réponses, éboulis, boussole, CTF, et les ${sc.length()}×2×5 scripts identiques au Python")
    ko = 0                                               // idée 25 : les 3 niveaux d'indice (l'étape à trou, la réponse)
    for (i in 0 until parties.length()) {
        val p = parties.getJSONObject(i)
        val ind = p.getJSONObject("indices")
        for (et in Sommet.INDICES) for (sh in listOf("bash", "sh"))
            if (Sommet.reponseIndice(p.getString("graine"), et, sh) != ind.getJSONObject(et).getString(sh)) { ko++; println("    ${p.getString("graine")} indice $et $sh") }
    }
    val trous = v.getJSONArray("trous")
    for (i in 0 until trous.length()) {
        val x = trous.getJSONObject(i)
        val et = Sommet.trouDe(x.getString("cmd"))
        if (et != (if (x.isNull("et")) null else x.getString("et"))) { ko++; println("    trou ${x.getString("cmd")} : $et") }
        if (et != null) for (sh in listOf("bash", "sh")) if (Sommet.commandeIndice(et, sh) != x.getJSONObject("commande").getString(sh)) { ko++; println("    commande $et $sh") }
    }
    verifierSo(ko == 0, "les 3 niveaux d'indice : ${trous.length()} étapes reconnues, ${Sommet.INDICES.size} réponses × 2 shells identiques au Python")
    ko = 0
    for (x in (0 until v.getJSONArray("defis").length()).map { v.getJSONArray("defis").getJSONObject(it) })
        if (Sommet.defiTypes(x.getString("valeur"), lstSo(x.getJSONArray("possibles"))) != lstSo(x.getJSONArray("types"))) ko++
    verifierSo(ko == 0, "le défi du jour : mêmes exercices tirés de la graine du jour")
    ko = 0
    for (x in (0 until v.getJSONArray("cordee").length()).map { v.getJSONArray("cordee").getJSONObject(it) }) {
        val k = Deploie.cordees(x.getString("ligne")).map { listOf("${it.seg}", it.cmd, it.outil, it.geste, it.de, it.vers) }
        val a = (0 until x.getJSONArray("cordees").length()).map { x.getJSONArray("cordees").getJSONObject(it) }
            .map { listOf("${it.getInt("seg")}", it.getString("cmd"), it.getString("outil"), it.getString("geste"), it.getString("de"), it.getString("vers")) }
        if (k != a) { ko++; println("    cordée ${x.getString("ligne")} : $k ≠ $a") }
    }
    verifierSo(ko == 0, "la cordée de la vue déployée : mêmes gestes")

    println("2. L'ouverture : 3 mondes au palier 3")
    jeuSo.partie = "1"
    val h = Histoire.h(jeuSo)
    // La pierre la plus lourde de cette partie porte un nom avec espace, présent dans deux dossiers.
    h.put("born", 1700000004L)
    val faits = h.optJSONArray("faits") ?: JSONArray().also { h.put("faits", it) }
    val ailes = h.optJSONArray("ailes") ?: JSONArray().also { h.put("ailes", it) }
    for (c in listOf("reveil", "nid", "bibliotheque", "cave")) { for (l in Histoire.PAR_CHAP[c]!!.lecons) faits.put(l); ailes.put(c) }
    val ann = h.optJSONArray("mondes_annonces") ?: JSONArray().also { h.put("mondes_annonces", it) }
    for (c in Histoire.CHAPITRES) if (c.monde && c.id != "sommet") ann.put(c.id)   // les autres mondes : déjà annoncés
    h.remove("chap")
    jeuSo.xp = 10 * 30 * 30
    fun palier(c: String) { for (l in Histoire.PAR_CHAP[c]!!.lecons.take(4)) if (l !in lstSo(faits)) faits.put(l) }
    palier("port"); palier("citadelle")
    tapeSo("ls")
    verifierSo(!Histoire.ouvert(jeuSo, "sommet") && Sommet.mondesAuPalier(jeuSo).size == 2, "deux mondes au palier 3 : fermé (${Sommet.manque(jeuSo)})")
    val P = Programme.donnees().getJSONArray("mondes")
    P.put(JSONObject().put("id", "forge_test").put("chapitre", "port").put("paliers", JSONArray(listOf("port0", "port1", "port2", "port3"))))
    verifierSo(Sommet.mondesAuPalier(jeuSo).size == 3, "un monde ajouté plus tard à programme.json compte, sans rien changer au Sommet")
    P.remove(P.length() - 1)
    palier("machinerie")
    verifierSo("sm3" in Sommet.leconsQuiOuvrent(), "le palier 3 d'un monde annonce le Sommet dès la leçon finie")
    tapeSo("ls")
    verifierSo(Histoire.ouvert(jeuSo, "sommet"), "trois mondes au palier 3 : le Sommet s'ouvre")
    Histoire.annoncerMonde(jeuSo)
    verifierSo("sommet" in lstSo(Histoire.h(jeuSo).optJSONArray("mondes_annonces")), "annoncé une fois")
    tapeSo("ls")
    verifierSo(listOf("refuge.txt", Sommet.CARNET).all { !Sommet.lire(jeuSo, it).isNullOrBlank() },
        "refuge et carnet présents dans le décor virtuel")
    val avant = fichiersHorsSo(jeuSo.home, jeuSo.terrain)
    println("3. Le Sommet simulé, du refuge au drapeau")
    fun sansEffet(c: String, attendu: String? = null) {
        val etape = lecSo()
        val docs = Sommet.documents(jeuSo)
        val profil = jeuSo.extra.optJSONObject("sommet")?.toString()
        val s = tapeSo(c)
        val action = if (attendu == null) "refus" else "relecture"
        verifierSo(suspendueSo && s.isNotBlank() && (attendu == null || attendu == s) &&
            lecSo() == etape && docs == Sommet.documents(jeuSo) &&
            profil == jeuSo.extra.optJSONObject("sommet")?.toString(), "$action sans mutation · $c")
    }
    fun refuser(c: String) = sansEffet(c)
    fun reprise() {
        val docs = Sommet.documents(jeuSo)
        val module = jeuSo.extra.getJSONObject("sommet")
        jeuSo.extra.put("sommet", JSONObject(module.toString()))
        verifierSo(docs == Sommet.documents(jeuSo), "documents identiques après relecture du module JSON")
    }
    refuser("sommet fragile")
    tapeSo("cd ~/terrain_terminagotchi/sommet")
    verifierSo(lecSo() == ("som0" to 1), "entrer au Sommet choisit le monde : ${lecSo()}")
    val lectures = mutableMapOf<String, Pair<String, String>>()
    fun relire(cle: String) {
        val (ligne, sortie) = lectures.getValue(cle)
        sansEffet(ligne, sortie)
    }
    // Oracles indépendants des fonctions de réponse du jeu.
    val date = Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}")
    val alerte = Regex("^[0-9-]{10} \\[(ALERTE|ERREUR)\\]")
    fun journal() = checkNotNull(Sommet.lire(jeuSo, "journal.log")).trimEnd('\n').lines()
    fun dates() = journal().flatMap { l -> date.findAll(l).map { it.value } }.toSet().size
    fun alertes() = journal().filter { alerte.containsMatchIn(it) }
    fun pierres() = Sommet.documents(jeuSo).filterKeys { it.startsWith("sommet/eboulis/") }
        .map { (k,v) -> k.removePrefix("sommet/") to v.toByteArray(Charsets.UTF_8).size }.sortedByDescending { it.second }
    fun nom(p: Pair<String, Int>) = p.first.substringAfterLast('/').removeSuffix(".txt")
    val proteges = mutableMapOf<String, String>()
    val graine = Sommet.graine(jeuSo)
    val (cap, pas) = Sommet.mission(graine)
    val lieu = Sommet.lieu(graine, cap, pas)
    val casse = Sommet.script("casse", "sh")
    val boucle = Sommet.script("boucle", "sh")
    val repares = mutableMapOf<String, String>()
    fun copieProfil(test: () -> Unit) {
        val original = jeuSo.extra
        val etape = lecSo()
        try {
            jeuSo.extra = JSONObject(original.toString())
            test()
        } finally {
            jeuSo.extra = original
        }
        check(lecSo() == etape)
    }
    val ctf = Sommet.fichiersCtf(graine, "sh")
    val fragments = Sommet.fragments(graine)
    val porte = "ctf/porte_ouverte.txt"
    val ouvrir = "sh ctf/porte.sh -k ${fragments.first()}"
    val drapeau = "sommet drapeau TG{${fragments.joinToString("-")}}"
    val exploit = "sommet.trois_mondes"
    fun recompenses(attendu: Boolean, fin: Boolean) {
        val r = Recompenses.etat(jeuSo)
        val faveurs = r.getJSONArray("faveurs")
        val n = (0 until faveurs.length()).count { faveurs.getJSONObject(it).optString("exploit") == exploit }
        verifierSo(r.getJSONObject("exploits").has(exploit) == attendu && n == (if (attendu) 1 else 0),
            if (attendu) "un seul exploit et une seule faveur du Sommet" else "aucun exploit avant le bon drapeau")
        val q = Quetes.q(jeuSo)
        val voulu = if (fin) 1 else 0
        verifierSo(lstSo(q.optJSONArray("objets")).count { it == "piolet" } == voulu &&
            lstSo(q.optJSONArray("titres")).count { it == "maitre_du_sommet" } == voulu &&
            Histoire.fini(jeuSo,"sommet") == fin,
            if (fin) "piolet et titre remis une seule fois en fin de chapitre" else "pas de récompense de fin anticipée")
    }
    for (id in listOf("som0", "som1", "som2", "som3", "som4", "som5", "som6", "som7")) {
        for ((i, e) in Histoire.etapes(jeuSo, id).withIndex()) {
            if (id == "som0" && i == 0) continue
            check(lecSo() == (id to i)) { "Attendu $id.$i, obtenu ${lecSo()}" }
            when ("$id.$i") {
                "som1.0" -> refuser("sommet bivouac")
                "som1.2" -> refuser("sh fragile.sh ../carnet.txt")
                "som1.6" -> refuser("sh fragile.sh")
                "som2.1" -> refuser("rm brouillon.*")
                "som2.4" -> refuser("sh bivouac.sh -n 4")
                "som2.7" -> refuser("rm brouillon.000001")
            }
            val cle = "$id.$i"
            val cmd = when (cle) {
                "som3.0" -> {
                    for (rel in listOf("coffre/carnet de bord.txt", "sac.txt"))
                        proteges[rel] = checkNotNull(Sommet.lire(jeuSo,rel))
                    refuser("sommet eboulis")
                    e.cmd
                }
                "som3.4" -> {
                    relire("som3.3")
                    refuser("sommet dates ${dates() + 1}")
                    "sommet dates ${dates()}"
                }
                "som3.6" -> {
                    refuser(e.cmd.replace("alertes.txt", "sac.txt"))
                    e.cmd
                }
                "som3.7" -> {
                    relire("som3.5")
                    refuser("sommet alertes ${alertes().size + 1}")
                    "sommet alertes ${alertes().size}"
                }
                "som4.1" -> {
                    refuser("find .. -type f")
                    e.cmd
                }
                "som4.4" -> {
                    relire("som4.3")
                    val nomLourd = nom(pierres().first())
                    refuser("sommet lourd " + nom(pierres().first { nom(it) != nomLourd }))
                    "sommet lourd $nomLourd"
                }
                "som5.0" -> {
                    for ((k,v) in Sommet.documents(jeuSo)) if (k.startsWith("sommet/eboulis/") ||
                        k == "sommet/journal.log" || k == "sommet/alertes.txt") proteges[k.removePrefix("sommet/")] = v
                    refuser("sommet boussole")
                    e.cmd
                }
                "som5.2" -> {
                    relire("som5.1")
                    refuser("sommet ligne 5")
                    // Vérifier deux variantes sans achever le tour. Le parcours principal valide la troisième.
                    for (n in listOf(6, 7)) copieProfil {
                        val r = cmdSo.executer("sommet ligne $n")
                        verifierSo(r != null && !r.sansTour && Sommet.dansCarnet(jeuSo, "ligne"),
                            "ligne $n acceptée dans la copie du profil")
                    }
                    "sommet ligne 8"
                }
                "som5.3" -> {
                    copieProfil {
                        Sommet.ecrire(jeuSo, "casse.sh", casse + "# témoin de modification\n")
                        refuser(e.cmd)
                    }
                    check(Sommet.lire(jeuSo,"casse.sh") == casse)
                    e.cmd
                }
                "som5.7" -> {
                    relire("som5.6")
                    refuser("sommet bug total")
                    "sommet bug totl"
                }
                "som5.8" -> {
                    refuser(e.cmd.replace("boucle.sh", "casse.sh"))
                    e.cmd
                }
                "som6.2" -> {
                    relire("som6.0")
                    relire("som6.1")
                    refuser("sh boussole.sh -c $cap -p ${pas + 1}")
                    val autre = if (cap == "nord") "sud" else "nord"
                    refuser("sh boussole.sh -c $autre -p $pas")
                    verifierSo(Sommet.lire(jeuSo,"arrivee.txt") == null, "aucune arrivée avant la mission exacte")
                    "sh boussole.sh -c $cap -p $pas"
                }
                "som6.3" -> {
                    refuser("sommet arrivee " + if (lieu == "moraine") "cascade" else "moraine")
                    "sommet arrivee $lieu"
                }
                "som7.0" -> {
                    recompenses(false, false)
                    Sommet.etat(jeuSo).put("record_ctf", 37.5)
                    refuser(ouvrir)
                    e.cmd
                }
                "som7.4" -> {
                    for (lecture in listOf("som7.1","som7.2","som7.3")) relire(lecture)
                    for (rel in listOf("ctf/porte.sh", "ctf/registre.log")) copieProfil {
                        Sommet.ecrire(jeuSo, rel, ctf.getValue(rel) + "# témoin de modification\n")
                        refuser(ouvrir)
                        verifierSo(Sommet.lire(jeuSo, porte) == null, "porte fermée après altération de $rel")
                    }
                    refuser("sh ctf/porte.sh -k ${fragments[1]}")
                    refuser(drapeau)
                    verifierSo(Sommet.lire(jeuSo, porte) == null, "aucune ouverture sans la bonne clé")
                    ouvrir
                }
                "som7.5" -> {
                    refuser(ouvrir)
                    refuser("sommet drapeau TG{${fragments.reversed().joinToString("-")}}")
                    recompenses(false, false)
                    drapeau
                }
                "som7.6" -> {
                    refuser(drapeau)
                    recompenses(true, false)
                    e.cmd
                }
                else -> e.cmd
            }
            val s = tapeSo(cmd)
            if (cle in setOf("som3.3","som3.5","som4.3","som5.1","som5.6","som6.0","som6.1","som7.1","som7.2","som7.3")) lectures[cle] = cmd to s
            check(!suspendueSo && lecSo() != (id to i)) { "Étape bloquée à $id.$i · ${e.cmd} · $s" }
            when ("$id.$i") {
                "som1.0" -> verifierSo(Sommet.dansCarnet(jeuSo, "fragile") &&
                    Sommet.lire(jeuSo, "fragile.sh") == Sommet.script("fragile", "sh"), "texte initial de fragile.sh")
                "som1.2", "som1.5", "som1.7" -> verifierSo(Sommet.lire(jeuSo, "coffre/carnet de bord.txt") == null,
                    "aucune copie pendant l'erreur simulée $id.$i")
                "som1.4" -> verifierSo(Sommet.fragileSet(jeuSo) && !Sommet.fragileGuillemets(jeuSo), "option seule")
                "som1.6" -> {
                    verifierSo(Sommet.fragileGuillemets(jeuSo), "variable entre guillemets")
                    reprise()
                }
                "som1.8" -> verifierSo(Sommet.coffre(jeuSo), "copie fidèle dans le coffre virtuel")
                "som2.1" -> verifierSo(Sommet.brouillons(jeuSo) == listOf("brouillon.000001"), "brouillon laissé par sale.sh")
                "som2.4" -> {
                    verifierSo(Sommet.sac(jeuSo) && Sommet.brouillons(jeuSo) == listOf("brouillon.000001"),
                        "trois rations, seul le brouillon du bivouac est nettoyé")
                    reprise()
                }
                "som2.5" -> verifierSo(s.trim() == "1", "un seul brouillon restant")
                "som3.0" -> {
                    verifierSo(journal().size > 5 && Sommet.dansCarnet(jeuSo,"journal"), "journal installé et noté")
                    reprise()
                }
                "som3.1" -> verifierSo(s.trimEnd().lines() == journal().take(5), "cinq premières lignes du journal")
                "som3.2" -> verifierSo(s.trim().toIntOrNull() == journal().count { date.find(it)?.range?.first == 0 },
                    "seules les dates en début de ligne sont comptées")
                "som3.3" -> verifierSo(s.trim().toIntOrNull() == dates(), "dates distinctes, y compris dans le texte")
                "som3.5" -> verifierSo(s.trim().toIntOrNull() == journal().count { "ALERTE" in it || "ERREUR" in it },
                    "compte non ancré, y compris les fausses alertes")
                "som3.6" -> {
                    verifierSo(Sommet.lire(jeuSo,"alertes.txt")?.trimEnd('\n')?.lines() == alertes(), "alertes ancrées seules")
                    reprise()
                }
                "som3.8" -> verifierSo(s.trimEnd().lines() == alertes().map {
                    it.substring(8,10) + "/" + it.substring(5,7) + "/" + it.substring(0,4) + it.drop(10)
                }, "dates françaises à l'écran")
                "som4.0" -> {
                    verifierSo(pierres().size == 10 && ' ' in nom(pierres().first()), "dix pierres, la plus lourde a un nom composé")
                    reprise()
                }
                "som4.1" -> verifierSo(s.trimEnd().lines().sorted() == pierres().map { it.first }.sorted(), "les dix chemins complets")
                "som4.2" -> verifierSo(codeSo == 123 && s.isNotBlank(), "xargs sépare les mots et renvoie 123")
                "som4.3" -> {
                    val tailles = pierres()
                    val lignes = s.trimEnd().lines().map { it.trim().replaceFirst(Regex("\\s+"), " ") }
                    verifierSo(lignes == listOf("${tailles.sumOf { it.second }} total") +
                        tailles.take(5).map { "${it.second} ${it.first}" }, "total et cinq premiers fichiers en octets")
                }
                "som4.5" -> verifierSo(s.trim() == "pierres : ${pierres().size}", "nombre de pierres dans la substitution")
                "som5.0" -> verifierSo(Sommet.lire(jeuSo, "casse.sh") == casse && Sommet.lire(jeuSo, "boucle.sh") == boucle,
                    "les deux scripts à corriger proviennent du jeu")
                "som5.1" -> verifierSo(codeSo == 2 && "line 8" in s && "fi" in s, "diagnostic de syntaxe simulé à la ligne 8")
                "som5.3" -> {
                    repares["casse.sh"] = casse.lines().mapIndexed { n,l -> if (n == 5) "$l; then" else l }.joinToString("\n")
                    verifierSo(Sommet.casseOk(jeuSo) && Sommet.lire(jeuSo, "casse.sh") == repares["casse.sh"],
                        "seule la sixième ligne est corrigée")
                    reprise()
                }
                "som5.4" -> verifierSo(codeSo == 0 && "100" in s, "les quatre étages donnent cent marches")
                "som5.5" -> verifierSo(s.trimEnd().endsWith("0"), "le cumul initial reste nul")
                "som5.6" -> verifierSo("totl" in s && Sommet.lire(jeuSo, "boucle.sh") == boucle,
                    "la trace montre la faute sans modifier la boucle")
                "som5.8" -> {
                    repares["boucle.sh"] = boucle.replace("totl=", "total=")
                    verifierSo("5450" in s && Sommet.boucleOk(jeuSo) && Sommet.lire(jeuSo, "boucle.sh") == repares["boucle.sh"],
                        "le cumul corrigé est de 5450")
                    reprise()
                }
                "som6.0" -> verifierSo(Sommet.lire(jeuSo,"boussole.sh") == Sommet.scriptBoussole(graine,"sh") &&
                    Sommet.lire(jeuSo,"arrivee.txt") == null, "boussole fournie sans arrivée anticipée")
                "som6.1" -> verifierSo("-c" in s && "-p" in s && "--help" in s, "l'aide donne le cap et les pas")
                "som6.2" -> {
                    verifierSo(Sommet.arriveeOk(jeuSo) && Sommet.lire(jeuSo,"arrivee.txt") == "$lieu\n",
                        "la mission exacte écrit une ligne terminée")
                    reprise()
                }
                "som6.4" -> verifierSo("-o, --only-matching" in s, "aide de grep simulée")
                "som7.0" -> {
                    val poses = Sommet.documents(jeuSo).filterKeys { it.startsWith("sommet/ctf/") }
                    verifierSo(poses == ctf.mapKeys { "sommet/" + it.key }, "registre, porte, cache et leurres du profil")
                    reprise()
                }
                "som7.1" -> verifierSo(s.trim() == "fragment1=${fragments[0]}", "le registre écarte les deux leurres")
                "som7.2" -> verifierSo(s.trim() == "fragment2=${fragments[1]}", "seule la cache .frag est lue")
                "som7.3" -> verifierSo("-k" in s && Sommet.lire(jeuSo, porte) == null, "l'aide ne déverrouille pas la porte")
                "som7.4" -> {
                    verifierSo(s.trim() == "fragment3=${fragments[2]}" &&
                        Sommet.lire(jeuSo, porte) == "fragment3=${fragments[2]}\n", "troisième fragment affiché et enregistré")
                    reprise()
                }
                "som7.5" -> {
                    verifierSo(Sommet.dansCarnet(jeuSo,"drapeau"), "le carnet valide le drapeau")
                    recompenses(true, false)
                }
                "som7.6" -> {
                    val types = lstSo(Sommet.etat(jeuSo).optJSONArray("defi_local"))
                    verifierSo("Défi local" in s && "https://" !in s && types.size == 3 && types.distinct().size == 3 &&
                        types.withIndex().all { (n, typ) ->
                            s.lines().any { it.trimStart().startsWith("${n+1}.") && t("ent.type.$typ.titre") in it }
                        }, "trois exercices locaux numérotés selon le profil")
                    reprise()
                }
                "som7.7" -> {
                    verifierSo(Entrainement.ecranGrades() in s, "grades consultés dans le jeu")
                    recompenses(true, false)
                }
                "som7.8" -> {
                    val etat = Sommet.etat(jeuSo)
                    verifierSo(t("som.records.titre") in s && "6 actions" in s && etat.optInt("record_ctf_actions") == 6 &&
                        etat.optDouble("record_ctf") == 37.5, "six actions malgré les relectures et refus, ancien chrono conservé")
                    recompenses(true, true)
                }
                "som2.7" -> verifierSo(Sommet.propre(jeuSo) && Sommet.coffre(jeuSo) && Sommet.sac(jeuSo),
                    "nettoyage ciblé sans perte du coffre ni du sac")
            }
        }
    }
    reprise()
    verifierSo((0..7).all { "som$it" in Histoire.faits(jeuSo) } && Histoire.fini(jeuSo, "sommet"), "huit leçons validées")
    verifierSo(ctf.all { (rel,v) -> Sommet.lire(jeuSo,rel) == v } &&
        Sommet.lire(jeuSo, porte) == "fragment3=${fragments[2]}\n", "les indices et la porte ouverte persistent")
    verifierSo(repares.all { (k,v) -> Sommet.lire(jeuSo,k) == v } && Sommet.lire(jeuSo,"arrivee.txt") == "$lieu\n",
        "les corrections et la destination persistent")
    verifierSo(proteges.all { (rel, valeur) -> Sommet.lire(jeuSo, rel) == valeur } &&
        Sommet.coffre(jeuSo) && Sommet.sac(jeuSo) && Sommet.alertesTxt(jeuSo), "coffre, sac et alertes inchangés")
    refuser(drapeau)
    refuser("sommet records")
    recompenses(true, true)
    verifierSo(Quetes.compte(jeuSo, "sommet/tas", "caillou_.*") == 7, "les sept cailloux de m25 sont virtuels")
    verifierSo(File(jeuSo.terrain, "sommet").walkTopDown().none { it.isFile } &&
        (fichiersHorsSo(jeuSo.home, jeuSo.terrain) - avant).isEmpty(), "aucun document du Sommet sur disque")

    println("4. Les légendaires et le dessin")
    val som = (0 until P.length()).map { P.getJSONObject(it) }.first { it.optString("id") == "sommet" }
    val leg = lstSo(som.getJSONArray("legendaires"))
    verifierSo(leg.size == 8 && "abyssor" !in leg, "le Sommet nomme 8 légendaires existantes")
    val tl = ToileSo()
    SommetDessin.cordee(tl, Deploie.cordees("bash -x boucle.sh")[0], 0.4, 0f, 0f, 320f, 96f, 1f)
    verifierSo(tl.n > 8 && tl.textes.any { "bash -x" in it }, "la cordée se dessine (${tl.n} traits)")
    val tl2 = ToileSo()
    SommetDessin.refuge(tl2, 0.3, 0f, 0f, 320f, 180f, 1f)
    verifierSo(tl2.n > 6, "le refuge de repli se dessine")

    println("\n$okSo ✔, $koSo ✖")
    if (koSo > 0) System.exit(1)
}

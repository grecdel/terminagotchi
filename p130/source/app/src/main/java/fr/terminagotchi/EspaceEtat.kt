package fr.terminagotchi

/**
 * Ce qui vit dans l'espace de travail du téléphone, sans rien d'Android (testé sur la JVM : tests/jvm/Espace.kt) :
 * la créature du bureau (BureauVie : respiration, clignements, poses), son cerveau (Cerveau.kt) qui choisit sa pose,
 * l'île et ses événements, la vue déployée de la dernière commande (Deploie.kt), et le modèle que dessine
 * EspaceDessin. EspaceVue (la View) s'occupe seulement du temps, du dessin et des touchers.
 */
class EspaceEtat(private val jeu: Jeu, private val dossier: () -> java.io.File, private val chemin: () -> String) {
    val modele = EspaceDessin.Modele()
    val cerveau = Cerveau.Vivant()
    val creature = BureauVie.Creature(600f, surPlace = true)
    val ile = BureauVie.Ile()
    private var resume: BureauVie.Resume? = null
    var tourCerveau = -1e9
    private var album: Poses.Album? = null
    private var cleAlbum = ""
    private var avant: Map<String, Double>? = null
    private var totalAvant = -1

    var classe: Boolean
        get() = modele.classe
        set(v) { modele.classe = v; confort() }

    /** Lecture et confort (Confort.kt) : la taille du texte agrandit tout l'espace ; le mode calme calme la créature. */
    fun confort() {
        val r = Confort.reglages(if (jeu.existe) jeu else null)
        modele.confort = r
        modele.zoom = (if (modele.classe) 1.3f else 1f) * r.zoom
        creature.calme = r.calme
    }

    /** Après chaque commande (et à l'ouverture) : relire le jeu. code : le code de sortie de la dernière commande. */
    fun rafraichir(code: Int?, maintenant: Double) {
        if (!jeu.existe) return
        val m = modele
        m.nom = jeu.nom
        m.especeStade = Regles.espece(jeu.stade, jeu.forme, jeu.especeCompagnon)
        val p = Maison.pieceDe(jeu)
        m.lieuChip = if (!p.isNullOrEmpty()) "$p · " + Langue.ou("esp.biome.$p", p) else ""
        m.ici = p?.takeIf { it in EspaceDessin.LIEUX_CARTE }
        m.iciNom = p?.let { Langue.ou("esp.biome_long.$it", it) } ?: ""
        m.cwd = chemin()
        // les envies (et ce que la dernière commande a donné)
        val vals = try { Envies.valeurs(jeu) } catch (e: Exception) { emptyMap() }
        val av = avant ?: vals
        m.envies = Envies.ENVIES.map { k -> Triple(Envies.nom(k), k, (vals[k] ?: 0.0) to ((vals[k] ?: 0.0) - (av[k] ?: 0.0) > 0.4)) }
        if (jeu.total != totalAvant) {
            m.gains = if (avant == null) "" else Envies.ENVIES.map { k -> (vals[k] ?: 0.0) - (av[k] ?: 0.0) to k }
                .sortedByDescending { it.first }.take(2).filter { it.first >= 0.5 }
                .joinToString(" · ") { Envies.nom(it.second).lowercase() + " +" + Math.round(it.first) }
            avant = vals
            totalAvant = jeu.total
        }
        // l'album de la créature et de l'équipe
        val cle = "${jeu.especeCompagnon}/${jeu.stade}/${jeu.shiny}"
        if (cle != cleAlbum) { album = try { Poses.album(jeu) } catch (e: Exception) { album }; cleAlbum = cle }
        m.album = album
        // le cerveau relit le jeu (une commande tapée, ratée), et l'île annonce les événements
        val sig = cerveau.lireJeu(jeu, code)
        if (sig["commande_tapee"] == true) {
            cerveau.tour(sig, maintenant)
            tourCerveau = maintenant
            creature.reagir("mange")
        }
        val statut = when (cerveau.etat) { "mange" -> "mange"; "dort" -> "dort"; "faim" -> "faim"; else -> "pret" }
        val eq = mutableListOf(EspaceDessin.Membre(album, jeu.nom, m.especeStade, statut, true))
        try {
            val caps = Explo.captures(jeu)
            for (i in maxOf(0, caps.length() - 4) until caps.length()) {
                val c = caps.optJSONObject(i) ?: continue
                val e = Bestiaire.espece(c.optString("espece")) ?: continue
                val st = c.optString("stade", "bebe").ifEmpty { "bebe" }
                val al = try { Poses.albumEspece(e, st, c.optBoolean("shiny"), Glitch.de(c)) } catch (x: Exception) { null }
                eq.add(EspaceDessin.Membre(al, c.optString("nom").ifEmpty { e.nom }, e.nom + " · " + Equipe.nomStade(st), "pret", false))
            }
        } catch (e: Exception) { }
        m.equipe = eq
        // les lieux de la carte
        val lieux = HashMap<String, Pair<String, String>>()
        for (piece in Maison.PIECES) {
            if (!java.io.File(jeu.terrain, piece).isDirectory) continue
            val mq = try { Maison.marques(jeu, piece) } catch (e: Exception) { "" }
            lieux[piece] = Langue.ou("esp.biome.$piece", piece) to when {
                "✓" in mq -> "reveille"; "▶" in mq -> "en_cours"; else -> "brume"
            }
        }
        m.lieux = lieux
        // 3 nov. : la carte du réveil (CarteEtat.kt) ; un biome qui se réveille : l'onglet Carte s'ouvre
        carte.effets = niveauEffets()
        try { carte.rafraichir() } catch (e: Exception) { }
        m.carte = carte.m
        if (carte.veutEtreVue() && "carte" in m.onglets && carte.effets != "aucun") m.onglet = "carte"
        m.cerveau = cerveau
        val r = BureauVie.Resume(jeu.total, jeu.lecon, jeu.etape, jeu.faim, jeu.module("dressage").has("en_cours"))
        for (k in BureauVie.evenements(resume, r)) { ile.annoncer(t(k)); break }
        resume = r
        apparence(maintenant)
    }

    // ------------------------------------------------------------ l'apparence (thème, interface évolutive, rangement)
    val arrivees = HashMap<String, Double>()
    var rangement = false
    var options = false
    /** la petite question des grands (avant « Tout afficher ») : TerminalActivity lit la réponse dans le terminal */
    var question: Pair<String, String>? = null
    var bulleNeuve: String? = null

    fun apparence(maintenant: Double) {
        val m = modele
        confort()
        m.theme = Apparence.theme(jeu)
        val vis = Apparence.visibles(jeu)
        m.onglets = Apparence.onglets(jeu)
        if (m.onglet !in m.onglets) m.onglet = "terminal"
        m.ordreOnglets = Apparence.ordreOnglets(jeu)
        m.bandes = Apparence.bandes(jeu).filter { it.id != "deploie" || "deploie" in vis }
        m.caches = Apparence.caches(jeu).filter { it != "deploie" || "deploie" in vis }
        m.envies_visibles = "envies" in vis
        if ("equipe" !in vis) m.equipe = emptyList()
        m.dispo = Apparence.nomDisposition(jeu)
        m.tout = Apparence.a(jeu).optBoolean("tout")
        m.mienne = Apparence.a(jeu).has("mienne")
        val neufs = Apparence.prendreAnnonces(jeu)
        for (n in neufs) arrivees[n] = maintenant
        if (neufs.isNotEmpty()) {
            bulleNeuve = t("app.pan.${neufs.last()}.dit")
            ile.annoncer(bulleNeuve!!)
            creature.reagir("salut")
            val de = Apparence.d().getJSONObject("telephone").getJSONObject("onglet_de")
            m.onglets.firstOrNull { de.optString(it, "") in neufs }?.let { m.onglet = it }
            jeu.sauver()
        }
    }

    /** La vue déployée d'une ligne (les lignes des tuyaux : calculer(), à part, car elles lancent des commandes sûres). */
    fun deployer(ligne: String, auto: Boolean = true): Deploie.Vue? {
        val dos = dossier()
        val v = Deploie.vue(ligne, existe(dos), auto && !Confort.calme(jeu)) ?: return null   // mode calme : pas à pas
        if (modele.vue?.auto == false) v.auto = false
        v.lieu = v.blocs.firstOrNull { it.g == "chemin" }?.let { Deploie.lieu(jeu, it, dos) }
        modele.vue = v
        return v
    }

    fun existe(dos: java.io.File): (String) -> Boolean {
        val session = Shell(jeu.home).also { it.dossier = dos }
        return session::existe
    }

    /** Ce qui passe dans les tuyaux de v (un shell à part, dans le même dossier). */
    fun calculer(v: Deploie.Vue) {
        val dos = dossier()
        val s = try {
            val sh = Shell(jeu.home).also { it.dossier = dos }
            Deploie.flux(v.ligne, { sh.executer(it) }, existe(dos))
        } catch (e: Exception) { null }
        v.sorties = s
    }

    /** Le temps passe (dt secondes) : la créature, l'île, la vue déployée, un tour du cerveau toutes les PAS s. */
    fun tick(dt: Double, maintenant: Double) {
        carte.tick(maintenant, modele.onglet == "carte")
        monde.tick(dt)
        if (modele.onglet == "monde") relireMonde(false)
        creature.tick(dt)
        ile.tick(dt)
        modele.vue?.avancer(dt)
        if (maintenant - tourCerveau >= cerveau.PAS) {
            cerveau.tour(cerveau.lireJeu(jeu, null), maintenant)
            tourCerveau = maintenant
        }
        poser()
    }

    /** La pose de la créature suit son cerveau (sinon : elle respire, cligne, s'étire). */
    private fun poser() {
        val voulu = cerveau.pose()
        val c = creature
        if (voulu == "dort") { if (c.etat != "dort") c.dormir(); return }
        if (c.etat == "dort") { c.reagir("etire"); return }
        if (voulu != "assis" && c.etat != voulu && (c.etat == "assis" || c.tEtat > c.duree)) c.changer(voulu, cerveau.PAS)
    }

    /** Juste avant de dessiner : ce qui bouge à chaque image. */
    fun preparer(maintenant: Double) {
        val m = modele
        m.t = maintenant
        m.monde = monde
        m.effets = niveauEffets()
        m.effetsReglage = jeu.module("effets").optString("niveau", "tous").ifEmpty { "tous" }
        confort()
        m.arrivees = arrivees.mapValues { maintenant - it.value }.filterValues { it < EspaceDessin.ARRIVEE }
        m.rangement = rangement
        m.options = options
        m.course = Apprendre.course(jeu)
        m.eclairs = Apprendre.eclairs(jeu)
        m.etat = cerveau.etat
        creatureTheme(m)
        m.anime = BureauVie.animer(creature)
        m.mini = BureauVie.miniVie(creature, maintenant)
        m.evenement = if (ile.etat == "evenement") ile.evenement else null
    }

    /** 16 : le bouton « Album » de la carte de la créature (TerminalActivity ouvre l'album par-dessus). */
    var ouvrirAlbum: (() -> Unit)? = null
    private var humeurVue = 0.0

    /** Le thème « créature » (3 nov.) : humeur du moment, fête, envie mystère, promenade. */
    private fun creatureTheme(m: EspaceDessin.Modele) {
        m.etatTexte = null; m.etatCouleur = null; m.glyphe = null; m.fete = false; m.promenade = null
        if (!jeu.existe || Creature.stadeCompagnon(jeu) == null) { m.albumOuvert = false; return }
        m.albumOuvert = true
        try {
            val c = Creature.c(jeu)
            m.surPlace = c.optBoolean("sur_place")
            creature.surPlace = m.surPlace
            if (m.surPlace && creature.etat == "marche") creature.changer("assis", 3.0)
            val h = Creature.humeur(jeu)
            when {
                h != null -> {
                    m.etatTexte = t("humeur.$h"); m.etatCouleur = Creature.couleur(h)
                    m.glyphe = Creature.infoHumeur(h).optString("glyphe").ifEmpty { null }
                    val ht = c.optJSONObject("humeur")?.optDouble("t", 0.0) ?: 0.0
                    if (ht != humeurVue) { humeurVue = ht; creature.reagir(Creature.infoHumeur(h).optString("reaction", "coeur")) }
                }
                Creature.envie(jeu) != null -> { m.etatTexte = t("cr.direct.envie"); m.etatCouleur = EspaceDessin.JAUNE }
                creature.etat == "marche" -> { m.etatTexte = t("cr.direct.promene"); m.etatCouleur = EspaceDessin.VERT }
            }
            m.fete = Creature.feteActive(jeu)
            if (!m.surPlace) { m.promenade = (creature.x / creature.largeur).coerceIn(0f, 1f); m.sol = Creature.typeEspece(jeu) ?: "plante" }
        } catch (e: Exception) { }
    }

    /** Un toucher sur une zone du dessin. Renvoie vrai si la hauteur peut changer (onglet). */
    fun toucher(a: String): Boolean {
        if (a.startsWith("rg:") || a.startsWith("opt:")) { reglerApparence(a); return true }
        if (a.startsWith("rv:")) return carte.toucher(a)
        when {
            a.startsWith("onglet:") -> { modele.onglet = a.substringAfter(":"); return true }
            a.startsWith("forcer:") -> {
                val et = a.substringAfter(":")
                cerveau.forcer(if (cerveau.force == et) null else et)
                tourCerveau = -1e9
            }
            a == "dep:suivant" -> modele.vue?.let { v -> if (v.auto) v.auto = false; v.suivant() }
            a == "creature" -> creature.reagir("coeur")
            a == "album" -> ouvrirAlbum?.invoke()
            a == "ile" -> ile.fermer()
            a.startsWith("equipe:") -> { modele.onglet = "equipe"; return true }
            a.startsWith("monde:") -> return monde.toucher(a)
        }
        return false
    }

    // ------------------------------------------------------------ le monde des biomes et les effets des commandes
    val monde = MondeVue()
    /** la carte du réveil (idées 31 à 39, 88) */
    val carte = CarteEtat(jeu)
    private val albums = HashMap<String, Poses.Album?>()

    fun toucherMonde(a: String, x: Float, y: Float) { if (a.startsWith("monde:")) monde.toucher(a, x, y) else toucher(a) }

    fun niveauEffets(): String {
        val n = jeu.module("effets").optString("niveau", "tous").ifEmpty { "tous" }
        return if (n == "tous" && Confort.calme(jeu)) "essentiels" else n     // mode calme : les effets essentiels
    }

    /** L'équipe dans le monde : le guide d'abord (Guide.membres : le compagnon puis les bestioles, les plus récentes). */
    fun equipeMonde(): List<MondeVue.Info> {
        val gid = try { Guide.g(jeu).optString("id", "compagnon") } catch (e: Exception) { "compagnon" }
        val out = mutableListOf<MondeVue.Info>()
        for (mb in (try { Guide.membres(jeu) } catch (e: Exception) { emptyList() }).take(60)) {
            val ind = mb.ind
            if (ind == null) {
                out.add(MondeVue.Info("compagnon", jeu.nom, mb.type, album, "enfant", gid == "compagnon", modele.especeStade, t("monde.compagnon"), null, false))
                continue
            }
            val e = Bestiaire.espece(ind.optString("espece")) ?: continue
            val st = ind.optString("stade", "bebe").ifEmpty { "bebe" }
            val cle = mb.id + "/" + e.id + "/" + st + "/" + ind.optBoolean("shiny") + "/" + ind.optString("variante") + "/" + ind.optBoolean("glitch")
            val al = albums.getOrPut(cle) { try { Poses.albumEspece(e, st, ind.optBoolean("shiny"), Glitch.de(ind)) } catch (x: Exception) { null } }
            val rar = try { Bestiaire.rareteDe(ind) } catch (x: Exception) { "commune" }
            out.add(MondeVue.Info(mb.id, ind.optString("nom").ifEmpty { e.nom }, mb.type, al, st, gid == mb.id, e.nom + " · " + Equipe.nomStade(st),
                e.description, if (rar == "commune") null else rar, ind.optBoolean("shiny")))
        }
        return out.sortedBy { !it.guide }
    }

    fun relireMonde(forcer: Boolean) {
        if (!jeu.existe) return
        try { monde.relire(jeu.terrain, equipeMonde(), Effets.relatif(jeu.terrain, dossier()), forcer) } catch (e: Exception) { }
    }

    /** Après une commande : ce qui a VRAIMENT changé dans le terrain (photo avant / après) se voit dans le monde ; la
     *  créature explique dans sa bulle, seulement les 3 premières fois (compteurs dans jeu.module("effets")). */
    fun effets(ligne: String, avant: Effets.Photo?, code: Int?, sortie: String, dossier: java.io.File) {
        if (avant == null) return
        val niveau = niveauEffets()
        val apres = Effets.photo(jeu.terrain, dossier)
        val evs = Effets.filtrer(Effets.evenements(ligne, avant, apres, code, sortie), niveau)
        if (evs.isEmpty()) return
        for (e in evs) if (e.getString("type") == "lire") try {
            val f = java.io.File(jeu.terrain, e.getString("chemin"))
            val ls = org.json.JSONArray(); f.readText().take(2000).split("\n").take(3).forEach { ls.put(it) }; e.put("lignes", ls)
        } catch (x: Exception) { }
        monde.preparer(evs)
        relireMonde(true)
        monde.lancer(evs)
        val ef = jeu.module("effets")
        val dits = ef.optJSONObject("dits") ?: org.json.JSONObject().also { ef.put("dits", it) }
        val k = Effets.aDire(dits, evs) ?: return
        if (modele.onglet == "monde") monde.dire(t(k)) else ile.annoncer(t(k))
        dits.put(k, dits.optInt(k) + 1)
        jeu.sauver()
    }

    /** Les touches du mode rangement et des options. Renvoie la question des grands à poser, s'il y en a une. */
    fun reglerApparence(a: String) {
        val p = a.split(":")
        when {
            a == "rg:fini" -> rangement = false
            a == "rg:origine" -> Apparence.origine(jeu)
            a == "rg:mienne" -> { Apparence.enregistrerMienne(jeu); ile.annoncer(t("esp.rg.enregistree")) }
            a.startsWith("rg:taille:") -> Apparence.tailler(jeu, p[2], p[3])
            a.startsWith("rg:cacher:") -> Apparence.cacher(jeu, p[2], true)
            a.startsWith("rg:remettre:") -> Apparence.cacher(jeu, p[2], false)
            a.startsWith("rg:onglet:") -> Apparence.avancerOnglet(jeu, p[2])
            a.startsWith("rg:dispo:") -> Apparence.choisirDisposition(jeu, p[2])
            a == "opt:fermer" -> options = false
            a.startsWith("opt:theme:") -> Apparence.choisirTheme(jeu, p[2])
            a.startsWith("opt:dispo:") -> Apparence.choisirDisposition(jeu, p[2])
            a == "opt:ranger" -> { options = false; rangement = true }
            a == "opt:sur_place" -> Creature.c(jeu).put("sur_place", !Creature.c(jeu).optBoolean("sur_place"))
            a.startsWith("opt:effets:") -> jeu.module("effets").put("niveau", p[2])
            a == "opt:course" -> Apprendre.a(jeu).put("course", !Apprendre.course(jeu))
            a == "opt:eclairs" -> Apprendre.a(jeu).put("eclairs", !Apprendre.eclairs(jeu))
            a.startsWith("opt:conf:") -> {
                val r = Confort.reglages(jeu)
                when (p[2]) {
                    "taille" -> Confort.regler(jeu, "taille", p[3].toInt())
                    "police" -> Confort.regler(jeu, "police", p[3])
                    "formes" -> Confort.regler(jeu, "formes", !r.formes)
                    "calme" -> Confort.regler(jeu, "calme", !r.calme)
                }
                confort()
            }
            a == "opt:tout" -> if (Apparence.a(jeu).optBoolean("tout")) Apparence.toutAfficher(jeu, false)
                else { question = Apparence.questionAdulte(); options = false }
            else -> return
        }
        jeu.sauver()
        apparence(modele.t)
    }

    /** Une bande tenue (appui long) puis lâchée à la place i. */
    fun deplacerBande(id: String, i: Int) { Apparence.deplacer(jeu, id, i); jeu.sauver(); apparence(modele.t) }
}

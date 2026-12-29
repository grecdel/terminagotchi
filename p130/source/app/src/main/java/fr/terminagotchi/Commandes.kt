package fr.terminagotchi

import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.net.Uri
import android.os.BatteryManager
import android.provider.Settings
import android.speech.tts.TextToSpeech
import org.json.JSONObject
import java.io.File
import java.util.Locale

/**
 * Le terminal enfant ne transmet au catalogue historique que les noms
 * complets de consultations locales. Aucun argument ni action du téléphone.
 */
class Commandes(
    private val act: Activity,
    private val jeu: Jeu,
    private val dossier: () -> File,
    /** pour les réponses qui arrivent plus tard (réseau) */
    private val plusTard: (String, Int?) -> Unit = { _, _ -> },
) {

    /** aller : dossier où emmener le joueur après la commande (donjon, ctf…). */
    /** petit : en plus petit (la carte de la maison tient alors dans la largeur de l'écran). */
    /** carte : ouvrir la carte qui pousse (CarteVue) ; texte est alors la même carte en `tree` annoté. */
    class Reponse(val texte: String, val saut: Int = 0, val couleur: Int? = null, val aller: File? = null, val petit: Boolean = false,
                  val carte: Boolean = false, val sonMenu: Boolean = false, val sansTour: Boolean = false, val code: Int = 0,
                  val sauverSansTour: Boolean = false)

    private var tts: TextToSpeech? = null
    private var ttsPret = false
    private var aDire: String? = null
    private var nombreSecret = 0
    private var essais = 0

    fun fermer() {
        tts?.shutdown()
    }

    /** Seul un exercice du terminal virtuel peut passer à Shell. */
    fun executer(ligne: String): Reponse? {
        if (locale(ligne)) {
            catalogue(if (modeleDocument(ligne.trim()) || modeleRecette(ligne.trim())) ligne.trim() else ligne.trim().lowercase())?.let { return it }
        } else if (Shell.exercice(ligne)) return null
        return Reponse("🔒 " + t("term.aide_pour_aide"), couleur = ORANGE)
    }

    private fun catalogue(ligne: String): Reponse? {
        if (modeleRecette(ligne)) return Recettes.repondre(jeu,dossier(),ligne)
        if (modeleDocument(ligne) || (ligne=="ss -tln" && Histoire.leconCourante(jeu)?.id=="cit16"))
            return DocumentsJeu.repondre(jeu, dossier(), ligne)
        if (modelePoste(ligne)) return PosteSimule.repondre(jeu, dossier(), ligne)
        if (modelePort(ligne)) return Port.simuler(jeu, dossier(), ligne)
        val mots = ligne.trim().split(Regex("\\s+"))
        val cmd = mots.first().lowercase()
        val reste = ligne.trim().substringAfter(' ', "").trim()
        // une fonction pas encore ouverte (Intro.kt, intro.json) : « pas encore », jamais une erreur
        val nom = if (cmd == "equipe" && reste.split(Regex("\\s+"))[0].lowercase() == "guide") "guide" else cmd
        Intro.bloque(jeu, nom, reste)?.let { return Reponse(it, couleur = ORANGE) }
        // « je ne connais pas » : jamais bloquant, on ouvre un Pont des Nombres (Maths.kt)
        if (Maths.estInconnu(ligne)) return Reponse(Maths.commande(jeu, ligne.trim()), couleur = BLEU)
        // `echo -n A | xxd -b` : le xxd du téléphone n'a pas -b, l'appli le fait (la Salle des Rouages, M2)
        Machines.xxdB(ligne)?.let { return Reponse(it, couleur = BLEU) }
        // `for i in $(seq 20); do sh cerveau.sh; atelier pas; done` : le shell du téléphone ne connaît pas `atelier`, l'appli déroule la boucle
        if (cmd == "for") Atelier.boucle(jeu, ligne, dossier())?.let { return Reponse(it, couleur = BLEU) }
        // apprendre en jouant (Apprendre.kt) : bac-a-sable, carnet, jour, enigme, jeux, course, examen, collection rares…
        Apprendre.commande(jeu, ligne)?.let { return Reponse(it, couleur = Apprendre.VERT) }
        return when (cmd) {
            "carte" -> if (reste.isEmpty()) Reponse(Maison.carte(jeu.also { Histoire.h(it) }).joinToString("\n"),
                couleur = ROSE, petit = true, carte = true) else null
            // ---------------------------------------------------- créature
            "caresse" -> jeu.animer("content").let { Reponse(Regles.auHasard("cre.caresse"), saut = 2, couleur = ROSE) }
            "danse" -> jeu.animer("victoire").let { Reponse(Regles.auHasard("cre.danse"), saut = 8, couleur = ROSE) }
            "parle" -> jeu.animer("parle").let { Reponse("« ${Regles.auHasard(Regles.TRAITS[jeu.trait] ?: Regles.OEUF)} »", couleur = ROSE) }
            "joue" -> joue(mots.getOrNull(1))
            "devine" -> devine(mots.getOrNull(1))
            "etat" -> etat()
            "envies", "envie" -> Reponse(Envies.ecran(jeu), couleur = ROSE)
            // 3 nov. : l'album des stades (dessiné par-dessus : TerminalActivity), ses goûts, l'envie mystère
            "album" -> Reponse(Creature.albumTexte(jeu, reste.ifEmpty { null }), couleur = ROSE)
            "gouts", "goûts" -> Reponse(Creature.gouts(jeu), couleur = ROSE)
            // « indice 2 » : un indice du CTF ; « indice » tout seul : l'envie mystère de la créature
            "indice" -> if (reste.toIntOrNull() != null) Reponse(Ctf.indice(jeu, reste), couleur = VERT)
                else Reponse(Creature.indice(jeu, mots.getOrNull(1)), couleur = ROSE)
            // la satiété : l'état, l'assiette du jour, la série ; « vacances [oui|non] » met la faim en pause
            "satiete", "satiété" -> Reponse((listOf(t("sat.ecran.titre")) + Satiete.lignes(jeu.also { it.tick() }).map { "  $it" }).joinToString("\n"), couleur = ROSE)
            // le son (Sons.kt) : silencieux par défaut ; son oui|non, son musique 30, son cris 60, son soir, son essai
            "son", "sons", "sound" -> Reponse(Sons.commande(jeu, reste), couleur = ROSE, sonMenu = reste.isBlank())
            "vacances" -> Reponse(Satiete.vacances(jeu, when (mots.getOrNull(1)?.lowercase()) {
                "oui", "on", "yes" -> true; "non", "off", "no" -> false; else -> null }), couleur = ROSE)
            // ---------------------------------------------------- salle d'entraînement (Entrainement.kt)
            "entrainement", "exercice" -> Reponse(Entrainement.commande(jeu, reste, dossier()), couleur = JAUNE)
            "badges" -> Reponse(Entrainement.commandeBadges(jeu, reste) + if (reste.isBlank()) "\n\n" + Apprendre.lignesMaitrise(jeu) else "", couleur = ROSE)
            "renomme" -> renomme(reste)
            // ---------------------------------------------------- progression et jeux
            "arbre", "aile", "ailes", "histoire" -> aile(reste)
            "collection" -> if ("--csv" in mots) Reponse(Donnees.collectionCsv(jeu, ligne.trim(), dossier()), couleur = BLEU)
                else Reponse(Explo.texteCollection(jeu), couleur = ROSE)
            "troupe" -> Reponse(if (reste.isBlank()) Equipe.texte(jeu) else Equipe.choisir(jeu, reste), couleur = ROSE)
            "anime" -> {
                val m = reste.split(Regex("\\s+")).filter { it.isNotEmpty() }
                val e = m.getOrNull(0)?.let { Bestiaire.espece(it) }
                val caps = Explo.captures(jeu)
                val ind = if (e == null) Equipe.active(jeu) else (caps.length() - 1 downTo 0).map { caps.getJSONObject(it) }
                    .firstOrNull { it.optString("espece") == e.nom }
                if (ind == null) Reponse(t("eq.aucune.tel"), couleur = ORANGE)
                else Reponse(Animations.jouer(act, ind, m.getOrNull(1) ?: ""), couleur = ROSE)
            }
            "dressage" -> Reponse(if (reste.trim() == "abandon") Dressage.abandonner(jeu) else t("dressa.abandon.aide"), couleur = ROSE)
            "cherche" -> Reponse(Recherche.chercher(reste), couleur = BLEU)
            "defi" -> if (reste == "records") Reponse(Defis.texteRecords(jeu))
                else { Defis.lancer(jeu); Reponse(t("defi.lance"), saut = 2, couleur = JAUNE) }
            "donjon" -> Donjon.entrer(jeu, reste).let { Reponse(it.texte, saut = 2, couleur = JAUNE, aller = it.aller) }
            "plan" -> Reponse(Donjon.plan(jeu, dossier()), couleur = JAUNE)
            "quetes", "quete", "journal" -> quetes(reste)
            "sac" -> Reponse(Donjon.texteSac(jeu), couleur = JAUNE)
            // equipe : la troupe ; equipe guide <nom> : changer de guide (Guide.kt) ; equipe <objet> : s'équiper au donjon
            "equipe" -> when {
                reste.isBlank() -> Reponse(Equipe.texte(jeu), couleur = ROSE)
                reste.split(Regex("\\s+"))[0].lowercase() == "guide" -> Reponse(Guide.commande(jeu, reste.substringAfter(' ', "").trim()), couleur = ROSE)
                else -> Reponse(Donjon.equipe(jeu, reste), saut = 2, couleur = JAUNE)
            }
            "guide" -> Reponse(Guide.commande(jeu, reste), couleur = ROSE)
            "types" -> Reponse(Guide.ecranTypes(), couleur = ROSE)
            "bois" -> Reponse(Donjon.bois(jeu, reste), saut = 2, couleur = JAUNE)
            "attaque" -> Donjon.attaque(jeu, dossier()).let { Reponse(it.texte, saut = 6, couleur = JAUNE, aller = it.aller) }
            "ctf" -> Ctf.ouvrir(jeu, reste).let { Reponse(it.first, couleur = VERT, aller = it.second) }
            "drapeau" -> drapeau(reste)
            "compte" -> compte(reste)
            "site" -> site(reste)
            "bestiaire" -> Reponse(Explo.fiche(jeu, reste), couleur = ROSE)
            "explique" -> Reponse(Explique.fiche(jeu, reste), couleur = BLEU)
            "maths" -> Reponse(Maths.commande(jeu, reste), couleur = BLEU)
            // ---------------------------------------------------- le Port (Port.kt) : le réseau, sans jamais sortir du téléphone
            "port" -> Reponse(Port.commande(jeu, reste), couleur = BLEU)
            "curl" -> Reponse(Port.curl(jeu, ligne.trim(), dossier()), couleur = BLEU)
            "nslookup", "host" -> Reponse(Port.nslookup(reste), couleur = BLEU)
            "serveur" -> Reponse(Port.serveur(jeu, reste), couleur = BLEU)
            "ss" -> Reponse(Port.ss(ligne.trim()), couleur = BLEU)
            // ---------------------------------------------------- la Crypte des Codes (Crypte.kt, CryptePgp.kt) : dans le terrain
            "gpg", "gpg2" -> Reponse(Crypte.gpg(jeu, ligne.trim(), dossier()), couleur = BLEU)
            // ---------------------------------------------------- la Tour des Ondes (Ondes.kt) : l'appli n'émet jamais
            "ondes" -> Reponse(Ondes.commande(jeu, reste, dossier()), couleur = BLEU)
            "mesh-envoie", "mesh-coupe", "mesh-route" -> Reponse(Ondes.commande(jeu, "$cmd $reste", dossier()), couleur = BLEU)
            // ---------------------------------------------------- l'Observatoire de l'IA (Observatoire.kt) : aucune vraie IA
            "observatoire" -> Reponse(Observatoire.commande(jeu, reste, dossier()), couleur = BLEU)
            "assistant" -> Reponse(Observatoire.assistant(jeu, reste, dossier()), couleur = BLEU)
            "agent" -> Reponse(Observatoire.agent(jeu, reste, dossier()), couleur = BLEU)
            "devine-type" -> Reponse(Observatoire.devineType(jeu, reste, dossier()), couleur = BLEU)
            "devine-mot" -> Reponse(Observatoire.devineMot(jeu, reste, dossier()), couleur = BLEU)
            // ---------------------------------------------------- la Salle des Données (Donnees.kt) : sur sa collection, dans le terrain
            "donnees" -> Reponse(Donnees.commande(jeu, ligne.trim().substringAfter(' ', ""), dossier()), couleur = BLEU)
            // ---------------------------------------------------- la Forge (Forge.kt) : les ateliers, la lanterne du site, la photo d'exemple
            "forge" -> Reponse(Forge.commande(jeu, ligne.trim().substringAfter(' ', ""), dossier()), couleur = BLEU)
            "awk" -> Donnees.awk(jeu, ligne.trim(), dossier())?.let { Reponse(it, couleur = BLEU) }   // avec un tuyau : le vrai shell
            "sqlite3" -> Reponse(Donnees.sqlite3(jeu, ligne.trim(), dossier()), couleur = BLEU)
            // ---------------------------------------------------- l'Atelier (Atelier.kt) : le robot simulé, aucun vrai matériel
            "atelier" -> Reponse(Atelier.commande(jeu, reste, dossier()), couleur = BLEU)
            "sync" -> sync()
            "indice" -> Reponse(Ctf.indice(jeu, reste), couleur = VERT)
            "edite" -> edite(reste)
            "doom" -> doom()
            "notifs" -> notifs(reste)
            "notif" -> notifVie(reste)
            // la bulle : la créature se promène par-dessus les autres applis (BulleService.kt)
            "bulle" -> Reponse(Bulle.commande(act, jeu, reste), couleur = ROSE)
            else -> null
        }
    }

    // ---------------------------------------------------------------- téléphone
    private fun lancer(intent: Intent, ok: String, exemple: String, arg: String = "x"): Reponse {
        if (arg.isEmpty()) return Reponse(t("tel.manque", "exemple" to exemple), couleur = ORANGE)
        return try {
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            act.startActivity(intent)
            Reponse(ok, saut = 2)
        } catch (e: ActivityNotFoundException) {
            Reponse(t("tel.aucune_appli"), couleur = ORANGE)
        }
    }

    private fun applisInstallees(): List<Pair<String, String>> {
        val pm = act.packageManager
        val i = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return pm.queryIntentActivities(i, 0)
            .map { it.loadLabel(pm).toString() to it.activityInfo.packageName }
            .distinctBy { it.second }
            .sortedBy { it.first.lowercase() }
    }

    private fun applis(filtre: String): Reponse {
        val liste = applisInstallees().filter { filtre.isEmpty() || it.first.contains(filtre, true) }
        if (liste.isEmpty()) return Reponse(t("tel.applis.aucune", "filtre" to filtre), couleur = ORANGE)
        val txt = liste.joinToString("\n") { "• ${it.first}" }
        return Reponse(txt + "\n" + t("tel.applis.pied", "n" to liste.size))
    }

    private fun ouvre(nom: String): Reponse {
        if (nom.isEmpty()) return Reponse(t("tel.ouvre.exemple"), couleur = ORANGE)
        val toutes = applisInstallees()
        val choix = toutes.firstOrNull { it.first.equals(nom, true) }
            ?: toutes.firstOrNull { it.first.startsWith(nom, true) }
            ?: toutes.firstOrNull { it.first.contains(nom, true) }
            ?: toutes.firstOrNull { it.second.contains(nom, true) }
            ?: return Reponse(t("tel.ouvre.introuvable", "nom" to nom), couleur = ORANGE)
        val intent = act.packageManager.getLaunchIntentForPackage(choix.second)
            ?: return Reponse(t("tel.ouvre.impossible", "nom" to choix.first), couleur = ORANGE)
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        act.startActivity(intent)
        return Reponse(t("tel.ouvre.ok", "nom" to choix.first, "paquet" to choix.second), saut = 3)
    }

    private fun web(texte: String): Reponse {
        val url = when {
            texte.isEmpty() -> return Reponse(t("tel.web.exemple"), couleur = ORANGE)
            texte.startsWith("http://") || texte.startsWith("https://") -> texte
            !texte.contains(' ') && texte.contains('.') -> "https://$texte"
            else -> "https://duckduckgo.com/?q=" + Uri.encode(texte)
        }
        return lancer(Intent(Intent.ACTION_VIEW, Uri.parse(url)), t("tel.web.ok", "url" to url), "web wikipedia.org")
    }

    private fun sms(mots: List<String>): Reponse {
        val numero = mots.getOrNull(1) ?: return Reponse(t("tel.sms.exemple"), couleur = ORANGE)
        val message = mots.drop(2).joinToString(" ")
        val i = Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + Uri.encode(numero)))
        if (message.isNotEmpty()) i.putExtra("sms_body", message)
        return lancer(i, t("tel.sms.ok"), "sms 0612345678 coucou")
    }

    private fun partage(texte: String): Reponse {
        if (texte.isEmpty()) return Reponse(t("tel.partage.exemple"), couleur = ORANGE)
        val i = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, texte)
        return lancer(Intent.createChooser(i, t("tel.partage.titre")), t("tel.partage.ok"), "")
    }

    private fun lampe(etat: String?): Reponse {
        val allumer = when (etat?.lowercase()) {
            "on" -> true
            "off" -> false
            else -> return Reponse(t("tel.lampe.exemple"), couleur = ORANGE)
        }
        return try {
            val cm = act.getSystemService(Context.CAMERA_SERVICE) as CameraManager
            val id = cm.cameraIdList.firstOrNull {
                cm.getCameraCharacteristics(it).get(CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
            } ?: return Reponse(t("tel.lampe.aucune"), couleur = ORANGE)
            cm.setTorchMode(id, allumer)
            Reponse(if (allumer) t("tel.lampe.on") else t("tel.lampe.off"), saut = 2)
        } catch (e: Exception) {
            Reponse(t("tel.lampe.erreur", "msg" to e.message), couleur = ORANGE)
        }
    }


    private fun batterie(): Reponse {
        val bm = act.getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        val pct = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val charge = if (bm.isCharging) t("tel.batterie.charge") else t("tel.batterie.batterie")
        return Reponse("🔋 $pct % · $charge")
    }

    private fun dis(texte: String): Reponse {
        if (texte.isEmpty()) return Reponse(t("tel.dis.exemple"), couleur = ORANGE)
        if (tts == null) {
            aDire = texte
            tts = TextToSpeech(act) { statut ->
                if (statut == TextToSpeech.SUCCESS) {
                    ttsPret = true
                    tts?.language = Locale.forLanguageTag(Langue.courante)
                    aDire?.let { tts?.speak(it, TextToSpeech.QUEUE_FLUSH, null, "tg") }
                    aDire = null
                }
            }
        } else if (ttsPret) {
            tts?.speak(texte, TextToSpeech.QUEUE_FLUSH, null, "tg")
        }
        return Reponse("🗣 « $texte »", saut = 2)
    }

    private fun reglages(quoi: String?): Reponse {
        val action = when (quoi?.lowercase()) {
            null, "" -> Settings.ACTION_SETTINGS
            "wifi" -> Settings.ACTION_WIFI_SETTINGS
            "bluetooth" -> Settings.ACTION_BLUETOOTH_SETTINGS
            "son" -> Settings.ACTION_SOUND_SETTINGS
            "ecran" -> Settings.ACTION_DISPLAY_SETTINGS
            "batterie" -> Intent.ACTION_POWER_USAGE_SUMMARY
            "applis" -> Settings.ACTION_APPLICATION_SETTINGS
            else -> return Reponse(t("tel.reglages.possibles"), couleur = ORANGE)
        }
        return lancer(Intent(action), t("tel.reglages.ok", "quoi" to (quoi ?: "")).trim(), "")
    }

    // ---------------------------------------------------------------- recensement (en ligne)
    /** Lance un appel réseau hors de l'écran, puis affiche le résultat dans le terminal. */
    private fun enLigne(travail: () -> JSONObject, ensuite: (JSONObject) -> String) {
        Thread {
            val r = travail()
            act.runOnUiThread {
                val msg = ensuite(r)
                jeu.sauver()
                plusTard(msg, BLEU)
            }
        }.start()
    }

    private fun adresse(): String = Recensement.serveur(Recensement.compte(jeu).optString("serveur"))

    /** Hors ligne même pour une partie déjà liée et les rappels automatiques.
     * Ne pas préparer de requête ni changer les données du compte. */
    @Suppress("UNUSED_PARAMETER")
    fun sync(forcer: Boolean = true, silencieux: Boolean = false): Reponse {
        return Reponse(if (silencieux) "" else "🔒 " + t("term.aide_pour_aide"), couleur = ORANGE)
    }

    private fun compte(reste: String): Reponse {
        val mots = reste.split(Regex("\\s+")).filter { it.isNotEmpty() }
        val c = Recensement.compte(jeu)
        val action = mots.firstOrNull()?.lowercase() ?: ""
        when (action) {
            "serveur" -> {
                val u = mots.getOrNull(1) ?: return Reponse(t("rec.adresse", "url" to c.optString("serveur").ifEmpty { t("reca.automatique") }))
                c.put("serveur", u.trimEnd('/'))
                return Reponse(t("rec.adresse.reglee", "url" to u), couleur = BLEU)
            }
            "creer" -> {
                if (Recensement.aUnCompte(jeu)) return Reponse(t("reca.deja_compte", "pseudo" to Entrainement.pseudoColore(jeu)), couleur = ORANGE)
                val pseudo = mots.getOrNull(1) ?: return Reponse(t("rec.creer.exemple"), couleur = ORANGE)
                var url = ""
                enLigne({
                    url = adresse()
                    if (url.isEmpty()) JSONObject().put("erreur", t("reca.err.pas_en_ligne"))
                    else Recensement.requete("$url/api/inscription", "POST",
                        JSONObject().put("pseudo", pseudo).put("appareil", Recensement.APPAREIL))
                }) { r ->
                    if (!r.has("cle")) return@enLigne "⚠ " + r.optString("erreur", t("rec.err.inscription"))
                    relier(r, url)
                    t("reca.bienvenue",
                        "pseudo" to Entrainement.pseudoColore(jeu, r.getString("pseudo")), "url" to "$url/joueur/${r.getString("pseudo")}") + texteSecours(r)
                }
                return Reponse(t("reca.inscription"), couleur = BLEU)
            }
            "lier" -> {
                val code = mots.getOrNull(1) ?: return Reponse(t("reca.lier.exemple"), couleur = ORANGE)
                var url = ""
                enLigne({
                    url = adresse()
                    if (url.isEmpty()) JSONObject().put("erreur", t("reca.err.pas_en_ligne"))
                    else Recensement.requete("$url/api/lier", "POST",
                        JSONObject().put("code", code).put("appareil", Recensement.APPAREIL))
                }) { r ->
                    if (!r.has("cle")) return@enLigne "⚠ " + r.optString("erreur", t("rec.err.liaison"))
                    relier(r, url)
                    t("reca.relie", "pseudo" to Entrainement.pseudoColore(jeu, r.getString("pseudo")))
                }
                return Reponse(t("reca.liaison"), couleur = BLEU)
            }
            "secours" -> {
                val code = mots.getOrNull(1) ?: return Reponse(t("rec.secours.exemple"), couleur = ORANGE)
                var url = ""
                enLigne({
                    url = adresse()
                    if (url.isEmpty()) JSONObject().put("erreur", t("reca.err.pas_en_ligne"))
                    else Recensement.requete("$url/api/secours/recuperer", "POST",
                        JSONObject().put("code", code).put("appareil", Recensement.APPAREIL))
                }) { r ->
                    if (!r.has("cle")) return@enLigne "⚠ " + r.optString("erreur", t("reca.secours.refuse"))
                    relier(r, url)
                    t("reca.secours.ok", "pseudo" to Entrainement.pseudoColore(jeu, r.getString("pseudo")))
                }
                return Reponse(t("reca.secours.cherche"), couleur = BLEU)
            }
            "partage" -> {
                val choix = mots.getOrNull(1)?.lowercase()
                if (choix != "on" && choix != "off") {
                    val etat = if (c.optJSONObject("partage")?.optBoolean("actif") == true) t("rec.active") else t("rec.desactive")
                    return Reponse(t("reca.partage.etat", "etat" to etat), couleur = BLEU)
                }
                c.put("partage", JSONObject().put("actif", choix == "on").put("date", System.currentTimeMillis()))
                if (Recensement.aUnCompte(jeu)) sync(forcer = true)
                return Reponse(if (choix == "on") t("reca.partage.on")
                    else t("rec.partage.off"), couleur = BLEU)
            }
            "oublier", "deconnexion", "sortir" -> {
                val cle = c.optString("cle")
                if (cle.isNotEmpty()) Thread {             // le site oublie la clé de ce téléphone
                    try { adresse().takeIf { it.isNotEmpty() }?.let { Recensement.requete("$it/api/deconnexion", "POST", JSONObject(), cle) } }
                    catch (e: Exception) { }
                }.start()
                // on garde l'adresse du site et le point de synchro de cette partie (pas de double envoi si on revient)
                Parties.baseDe(c).takeIf { it.isNotEmpty() }?.let { c.put("base_de", it) }
                c.remove("cle")
                c.remove("pseudo")
                c.remove("parties_cache")
                return Reponse(t("reca.oublie"), couleur = BLEU)
            }
        }
        if (!Recensement.aUnCompte(jeu)) {
            return Reponse(t("reca.sans_compte"), couleur = BLEU)
        }
        val cle = c.optString("cle")
        if (action == "code") {
            enLigne({
                val url = adresse()
                if (url.isEmpty()) JSONObject().put("erreur", t("reca.err.pas_en_ligne"))
                else Recensement.requete("$url/api/code", "POST", JSONObject(), cle)
            }) { r ->
                val jeton = r.optString("jeton", r.optString("code"))
                if (!r.has("code")) "⚠ " + r.optString("erreur", t("rec.err.code"))
                else t("reca.code", "code" to jeton)
            }
            return Reponse(t("reca.code.demande"), couleur = BLEU)
        }
        if (action == "site") {
            enLigne({
                val url = adresse()
                if (url.isEmpty()) JSONObject().put("erreur", t("reca.err.pas_en_ligne"))
                else Recensement.requete("$url/api/lien-site", "POST", JSONObject(), cle).put("_url", url)
            }) { r ->
                val lien = r.optString("lien")
                if (lien.isEmpty()) return@enLigne "⚠ " + r.optString("erreur", t("reca.err.lien"))
                val complet = r.optString("_url") + lien
                try {
                    act.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(complet)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                } catch (e: ActivityNotFoundException) {
                }
                t("rec.lien_site", "lien" to complet)
            }
            return Reponse(t("reca.lien.prepare"), couleur = BLEU)
        }
        val dernier = c.optLong("dernier")
        val quand = if (dernier > 0) java.text.SimpleDateFormat("HH:mm", java.util.Locale.FRANCE).format(java.util.Date(dernier)) else t("rec.jamais")
        val url = c.optString("serveur")
        return Reponse(t("reca.resume", "pseudo" to Entrainement.pseudoColore(jeu), "quand" to quand,
            "profil" to "$url/joueur/${c.optString("pseudo")}", "ctf" to "$url/ctf") +
            Recensement.phraseNuage(jeu).let { if (it.isEmpty()) "" else "\n$it" }, couleur = BLEU)   // idée 74
    }

    /** Le compte arrive dans la partie active (il suivra le joueur dans ses autres parties, voir Parties.kt). */
    private fun relier(r: JSONObject, url: String) {
        val pseudo = r.getString("pseudo")
        val c = Recensement.compte(jeu)
        val base = c.optJSONObject("base")
        val avant = Parties.baseDe(c)
        Recensement.enregistrer(jeu, pseudo, r.getString("cle"), url)
        // cette partie était déjà synchronisée avec CE compte : on n'envoie pas deux fois la même progression
        if (avant == pseudo && base != null) Recensement.compte(jeu).put("base", base)
        Recensement.compte(jeu).put("base_de", pseudo)
        jeu.sauver()
        sync(forcer = true)
    }

    private fun texteSecours(r: JSONObject): String {
        val s = r.optString("secours")
        if (s.isEmpty()) return ""
        return "\n\n" + t("reca.secours.donne", "code" to s)
    }

    /** site [bestiaire|captures|classement|ctf] : ouvre le site du recensement dans le navigateur. */
    private fun site(reste: String): Reponse {
        val c = Recensement.compte(jeu)
        val chemins = mapOf("bestiaire" to "/bestiaire", "captures" to "/captures", "classement" to "/classement", "ctf" to "/ctf")
        val page = reste.trim().lowercase()
        val pseudo = c.optString("pseudo")
        val suite = chemins[page] ?: if (pseudo.isNotEmpty()) "/joueur/$pseudo" else ""
        val connu = c.optString("serveur")
        Thread {
            val url = Recensement.serveur(connu)
            act.runOnUiThread {
                if (url.isEmpty()) {
                    plusTard(t("rec.site.injoignable"), ORANGE)
                } else {
                    try {
                        act.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url + suite)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                        plusTard("🌍 $url$suite", BLEU)
                    } catch (e: ActivityNotFoundException) {
                        plusTard("🌍 $url$suite  " + t("reca.site.sans_navigateur"), BLEU)
                    }
                }
            }
        }.start()
        return Reponse(t("reca.site.ouvre"), couleur = BLEU)
    }

    private fun drapeau(proposition: String): Reponse {
        val local = Ctf.valider(jeu, proposition)
        if (!local.startsWith("❌") || !Recensement.aUnCompte(jeu) || !proposition.trim().startsWith("TG{")) {
            return Reponse(local, saut = 4, couleur = VERT)
        }
        val cle = Recensement.compte(jeu).optString("cle")
        enLigne({
            val url = adresse()
            Recensement.requete("$url/api/drapeau", "POST", JSONObject().put("drapeau", proposition.trim()), cle)
                .put("_url", url)
        }) { r ->
            if (!r.optBoolean("ok")) return@enLigne "❌ " + r.optString("message", r.optString("erreur", t("rec.drapeau.refuse")))
            val url = r.optString("_url")
            if (r.optBoolean("nouveau")) {
                jeu.ajouterXp(40)
                jeu.stats["Intelligence"] = (jeu.stats["Intelligence"] ?: 0) + 3
                jeu.log(t("rec.drapeau.log", "titre" to r.optString("titre")))
            }
            buildString {
                append(t("reca.drapeau.ok", "titre" to r.optString("titre"), "score" to r.optInt("score"), "sur" to r.optInt("sur")))
                if (!r.optBoolean("nouveau")) append(t("rec.drapeau.deja"))
                append("\n📐 ${r.optString("lecon")}")
                if (!r.isNull("badge") && r.optString("badge").isNotEmpty()) append("\n" + t("reca.badge", "url" to url + r.optString("badge")))
                if (!r.isNull("badgeFinal") && r.optString("badgeFinal").isNotEmpty()) append("\n" + t("rec.drapeau.final", "url" to url + r.optString("badgeFinal")))
            }
        }
        return Reponse(t("reca.drapeau.site"), couleur = VERT)
    }

    // ---------------------------------------------------------------- progression et jeux
    /** aile · aile <nom ou numéro> (aussi arbre, l'ancien nom) : les ailes de la maison, choisir celle qu'on réveille. */
    private fun aile(choix: String): Reponse {
        Histoire.h(jeu)
        if (choix.isEmpty()) return Reponse(Histoire.lignesAiles(jeu).joinToString("\n"), couleur = ROSE)
        val cid = Histoire.chercherChapitre(choix)
            ?: return Reponse(t("hist.aile.inconnue", "nom" to choix) + "\n" + Histoire.lignesAiles(jeu).joinToString("\n"), couleur = ORANGE)
        return Reponse(Histoire.choisir(jeu, cid, dit = false), saut = 3, couleur = ROSE)
    }

    /** quetes · quetes suivre N : le journal des quêtes de la maison (puis celles du donjon, s'il y en a). */
    private fun quetes(reste: String): Reponse {
        val m = reste.split(Regex("\\s+")).filter { it.isNotEmpty() }
        if (m.size >= 2 && m[0].lowercase() in setOf("suivre", "follow", "s")) return Reponse(Quetes.suivre(jeu, m[1]), couleur = JAUNE)
        Histoire.h(jeu)
        var txt = Quetes.journal(jeu).joinToString("\n")
        if (jeu.module("donjon").has("quetes")) txt += "\n\n" + Donjon.texteQuetes(jeu)
        return Reponse(txt, couleur = JAUNE)
    }

    private fun edite(nom: String): Reponse {
        if (nom.isEmpty()) return Reponse(t("edite.exemple"), couleur = ORANGE)
        val f = when {
            nom.startsWith("~/") -> File(jeu.home, nom.removePrefix("~/"))
            nom.startsWith("/") -> File(nom)
            else -> File(dossier(), nom)
        }
        val camp = jeu.home.canonicalPath
        val c = try { f.canonicalPath } catch (e: Exception) { "" }
        if (c != camp && !c.startsWith("$camp/")) {        // liens suivis : jamais hors du camp (coulisses, Racine)
            return Reponse(t("edite.hors_maison"), couleur = ORANGE)
        }
        if (f.isDirectory) return Reponse(t("edite.dossier", "nom" to f.name), couleur = ORANGE)
        act.startActivity(Intent(act, EditeurActivity::class.java).putExtra("chemin", f.absolutePath))
        return Reponse(t("edite.ouvre", "nom" to f.name))
    }

    private fun doom(): Reponse {
        if (!File(jeu.terrain, "nid").isDirectory) {
            return Reponse(t("doom.ferme", "lecon" to t("lec.t1.titre")), couleur = ORANGE)
        }
        Doom.preparer(jeu)
        act.startActivity(Intent(act, DoomActivity::class.java))
        return Reponse(t("doom.lancement"), saut = 4)
    }

    private fun notifs(choix: String): Reponse {
        val n = jeu.module("notifs")
        when (choix.lowercase()) {
            "on" -> n.put("actives", true)
            "off" -> n.put("actives", false)
            else -> return Reponse(if (n.optBoolean("actives", true)) t("notifs.on.etat")
                else t("notifs.off.etat"))
        }
        return Reponse(if (n.optBoolean("actives")) t("notifs.on") else t("notifs.off"))
    }

    /** notif on / off / reglages : la créature en direct dans la barre de notification (NotifVie). */
    private fun notifVie(choix: String): Reponse {
        when (choix.lowercase()) {
            "on" -> {
                NotifVie.regler(act, true)
                if (!NotifVie.permise(act)) {           // Android 13+ : on demande la permission (réponse : TerminalActivity)
                    act.requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 2)
                    return Reponse(t("notifs.vie.permission"), couleur = ORANGE)
                }
                if (!NotifVie.autorisees(act)) return Reponse(t("notifs.vie.bloquee"), couleur = ORANGE)
                return Reponse(t("notifs.vie.on", "nom" to jeu.nom), saut = 2)
            }
            "off" -> {
                NotifVie.regler(act, false)
                return Reponse(t("notifs.vie.off"))
            }
            "reglages" -> return lancer(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                .putExtra(Settings.EXTRA_APP_PACKAGE, act.packageName), t("notifs.vie.reglages"), "")
        }
        val etat = if (NotifVie.voulue(act)) t("notifs.vie.on.etat", "n" to NotifVie.rationsDuJour(jeu), "max" to NotifVie.RATIONS)
            else t("notifs.vie.off.etat")
        return Reponse(if (NotifVie.voulue(act) && !NotifVie.autorisees(act)) etat + "\n" + t("notifs.vie.bloquee") else etat)
    }

    // ---------------------------------------------------------------- créature
    private fun joue(coup: String?): Reponse {
        val coups = listOf("pierre", "feuille", "ciseaux")
        val toi: String = coup?.lowercase() ?: ""
        if (toi !in coups) return Reponse(t("cre.joue.aide"), couleur = ROSE)
        val moi = coups.random()
        Envies.plaisir(jeu, "jeu", "mini")
        val emoji = mapOf("pierre" to "🪨", "feuille" to "📄", "ciseaux" to "✂")
        val resultat = when {
            moi == toi -> t("cre.joue.egalite")
            (toi == "pierre" && moi == "ciseaux") || (toi == "feuille" && moi == "pierre") ||
                (toi == "ciseaux" && moi == "feuille") -> t("cre.joue.gagne")
            else -> t("cre.joue.perdu")
        }
        return Reponse(t("cre.joue.resultat", "toi" to emoji[toi], "nom" to jeu.nom, "moi" to emoji[moi],
            "resultat" to resultat), saut = 3, couleur = ROSE)
    }

    private fun devine(n: String?): Reponse {
        if (nombreSecret == 0) {
            nombreSecret = (1..20).random()
            essais = 0
            if (n == null) return Reponse(t("cre.devine.debut"), couleur = ROSE)
        }
        val k = n?.toIntOrNull() ?: return Reponse(t("cre.devine.nombre"), couleur = ROSE)
        essais++
        return when {
            k < nombreSecret -> Reponse(t("cre.devine.plus"), couleur = ROSE)
            k > nombreSecret -> Reponse(t("cre.devine.moins"), couleur = ROSE)
            else -> {
                nombreSecret = 0
                jeu.ajouterXp(if (essais <= 5) 10 else 5)
                Envies.plaisir(jeu, "jeu", "mini")
                Reponse(t("cre.devine.trouve", "n" to k, "essais" to essais), saut = 8, couleur = ROSE)
            }
        }
    }

    private fun etat(): Reponse {
        val texte = listOf(
            jeu.titre(), jeu.texteFaim(), jeu.texteXp() + Satiete.ligneAttente(jeu).let { if (it.isEmpty()) "" else "  $it" }, jeu.texteStats(),
            t("cre.etat", "trait" to Regles.nomTrait(jeu.trait),
                "total" to jeu.total, "vus" to jeu.vus.size),
            t("app.arbre.competences", "liste" to (if (jeu.skills.isEmpty()) t("app.arbre.aucune") else jeu.skills.joinToString(", ") { Regles.nomSkill(it) })),
        ).joinToString("\n")
        return Reponse(texte, couleur = ROSE)
    }

    private fun renomme(nom: String): Reponse {
        if (nom.isEmpty()) return Reponse(t("cre.renomme.exemple"), couleur = ORANGE)
        val ancien = jeu.nom
        jeu.nom = nom.take(16)
        Recensement.compte(jeu).put("nomDate", System.currentTimeMillis())
        return Reponse(t("cre.renomme.ok", "ancien" to ancien, "nom" to jeu.nom), saut = 3, couleur = ROSE)
    }

    companion object {
        // Comparer toute la ligne : « carte » montre le monde, « carte lieu »
        // aurait ouvert une application extérieure. Aucune option implicite.
        private val LECTURES = setOf("carte", "etat", "envies", "envie", "album", "gouts", "goûts",
            "arbre", "aile", "ailes", "histoire", "guide", "types", "quetes", "quete", "journal", "sac", "plan")

        private val PORT = setOf("curl -v http://localhost:8042/", "port couches", "ss -tln",
            "ss -tln | grep 8042", "port carte", "ss -t", "ss -u", "port course", "port route",
            "ping -c 3 127.0.0.1", "port messager feu", "port eteins roche", "port éteins roche",
            "port guide", "port gardien", "port sceau")
        private val cheminPort = Regex("""port guide(?: (?:[a-z]{1,16}|…|[.]{3})){1,10}""")
        private val choixPort = Regex("""port sceau (?:[0-9]|[?])""")
        private val ordrePort = Regex("""echo "[a-zé ]{1,80}" > couches[.]txt""")
        fun modelePort(ligne: String) = ligne.length <= 190 && (ligne in PORT ||
            cheminPort.matches(ligne) || choixPort.matches(ligne) || ordrePort.matches(ligne))

        private val POSTE = setOf("free -h", "du -sh *", "rm vieux_carton.bin", "df -h",
            "du -sh ~/terrain_terminagotchi", "uptime", "uname -a", "getprop ro.product.model",
            "ps", "ps -a | wc -l", "date", "nproc", "machines ouvre", "head -5 /proc/cpuinfo",
            "grep -c ^processor /proc/cpuinfo", "machines monte 1", "printf '%x\\n' 65",
            "echo -n a | xxd -b", "machines interrupteurs pixel", "machines interrupteurs ?",
            "wc -c photo.bin", "machines unites", "uname -r", "machines reveil", "uname -srm",
            "getprop ro.build.version.release", "which ls", "machines orchestre", "machines licences",
            "machines boite", "machines range", "echo $$", "ls /proc/$$", "head -3 /proc/$$/status",
            "controle habitants", "sleep 5", "top -n 1 | head -5", "df -h .", "du -sh entrepot/*", "controle jauges",
            "echo \$home", "echo \$path | tr ':' '\\n'", "export couleur=bleu; sh -c 'echo \$couleur'",
            ". ./sac_a_dos.sh; echo \$poste", "controle journal", "tail -n 5 carnet_de_bord.log",
            "grep -c alerte carnet_de_bord.log", "logcat -d -t 5")
        private val reponsesPoste = listOf(
            "controle (?:path|alertes) (?:[?]|[0-9]{1,3})",
            "machines coeurs (?:[?]|[0-9]{1,3})",
            "machines memoire (?:[?]|[0-9]{1,8}(?:[.,][0-9]{1,2})?(?: ?(?:g|go|gio|gib|mio|mib|kio))?)",
            "machines monte 1(?: (?:[?]|[a-z][0-9])){6}",
            "machines allume (?:[?]|[01]{1,8})",
            "machines (?:reveil|orchestre)(?: [a-e?]){5}",
            "machines range(?: [cv?]){4}",
            "controle entrepot (?:[?]|[a-z_]{1,32}(?:[.]bin)?)"
        ).map(::Regex)
        fun modelePoste(s: String) = s.length <= 80 && (s in POSTE || reponsesPoste.any { it.matches(s) })

        // La casse change le sens des options, des variables et de la lettre codée.
        private val cassePoste = listOf("echo -n A | xxd -b","ps -A | wc -l","echo \$HOME",
            "echo \$PATH | tr ':' '\\n'","export COULEUR=bleu; sh -c 'echo \$COULEUR'",
            ". ./sac_a_dos.sh; echo \$POSTE","grep -c ALERTE carnet_de_bord.log").associateBy { it.lowercase() }

        // Un modèle est une donnée, jamais une expression libre. Seuls les champs ? sont variables.
        private val LABO = setOf(
            "donnees copiste",
            "sed 's/?/?/' carnet_du_soigneur.txt",
            "sed 's/?/?/g' carnet_du_soigneur.txt > carnet_corrige.txt",
            "diff carnet_du_soigneur.txt carnet_corrige.txt",
            "sed -n '2,4p' carnet_corrige.txt",
            "sed -i 's/?/?/g' carnet_du_soigneur.txt",
            "donnees calcul",
            "awk -F, 'NR<=5 {print \$1, \$4}' collection.csv",
            "awk -F, 'NR>1 {s+=\$4} END {print s}' collection.csv",
            "awk -F, 'NR>1 {s+=\$4; n++} END {print s/n}' collection.csv",
            "donnees moyenne ?",
            "cut -d, -f4 collection.csv | tail -n +2 | sort -n > attaques.txt",
            "donnees mediane ?",
            "sed -n '1p;\$p' attaques.txt",
            "donnees etendue ?",
            "donnees chaine",
            "grep -E 'eau|glace' collection.csv",
            "cut -d, -f1 collection.csv | tail -n +2 | sort -u | xargs echo",
            "mkdir -p enclos && cut -d, -f1 collection.csv | tail -n +2 | sort -u | sed 's|.*|enclos/&.txt|' | xargs touch",
            "sort -t, -k4 -nr collection.csv | head -3 | tee rapport.txt",
            "awk -F, 'NR>1 {s+=\$4; n++} END {print \"moyenne\", s/n}' collection.csv >> rapport.txt",
            "donnees bilan",
            "donnees base",
            "sqlite3 collection.db .tables",
            "sqlite3 collection.db \".schema creatures\"",
            "sqlite3 collection.db \"SELECT nom, attaque FROM creatures ORDER BY attaque DESC LIMIT 3;\"",
            "sqlite3 collection.db \"SELECT nom, variante FROM creatures WHERE type = 'eau';\"",
            "sqlite3 collection.db \"SELECT type, COUNT(*) FROM creatures GROUP BY type ORDER BY COUNT(*) DESC, type;\"",
            "donnees sql ?",
            "sqlite3 collection.db \"SELECT c.nom, e.habitat FROM creatures c JOIN especes e ON c.nom = e.nom LIMIT 5;\"",
            "sqlite3 collection.db \"SELECT AVG(attaque) FROM creatures;\""
        )
        private val champsLabo = LABO.filter { '?' in it }.associateWith { modele ->
            val champ = when {
                modele.startsWith("sed ") -> "[A-Za-z]{1,32}"
                modele.startsWith("donnees sql") -> "[a-z]{1,20}"
                else -> "[0-9]{1,4}(?:[.,][0-9]{1,3})?"
            }
            Regex(modele.split('?').joinToString(champ) { Regex.escape(it) })
        }
        fun modeleLabo(s: String): String? = when {
            s.length > 128 -> null
            s in LABO -> s
            else -> champsLabo.entries.firstOrNull { it.value.matches(s) }?.key
        }
        private val GARDE = setOf(
            "grep rm cadeau.sh",
            "chmod -x cadeau.sh",
            "citadelle ps",
            "kill ?",
            "citadelle tableau",
            "sha256sum tresor/carte.txt",
            "sha256sum -c empreintes_tresor.sha256",
            "echo ? > altere.txt",
            "tar cf coffre_de_secours.tar parchemins",
            "tar xf coffre_de_secours.tar",
            "rm -f parchemins/*.verrou",
            "sha256sum -c parchemins.sha256"
        )
        private val OBSERVATOIRE = setOf(
            "observatoire mission",
            "assistant mission_floue.txt",
            "echo \"?\" > mission.txt",
            "assistant mission.txt > rapport.txt",
            "observatoire verifier",
            "assistant mission_tri.txt > tri.txt",
            "wc -l creatures.txt tri.txt",
            "sort creatures.txt | diff - tri.txt",
            "sh test.sh",
            "observatoire oubli ?",
            "sort creatures.txt > tri.txt && sh test.sh",
            "observatoire secrets",
            "grep -n CLE config_partagee.txt",
            "sed -i '/CLE_API/d' config_partagee.txt",
            "echo \"CLE_API=exemple-pas-une-vraie-cle\" > .env",
            "chmod 600 .env",
            "echo .env >> .gitignore",
            "export CLE_API=exemple-pas-une-vraie-cle && echo \${#CLE_API}",
            "observatoire agent",
            "agent lance",
            "diff .avant/a_nourrir.txt a_nourrir.txt",
            "agent refuse ?",
            "agent valide",
            "agent boucle",
            "agent stop",
            "observatoire apprendre",
            "head -5 exemples.txt",
            "cut -d ' ' -f 4 exemples.txt | sort | uniq -c",
            "devine-type apprends exemples.txt",
            "devine-type teste nouvelle.txt",
            "observatoire piege ?",
            "observatoire biais",
            "cut -d ' ' -f 3 volcan.txt | sort | uniq -c",
            "cut -d ' ' -f 4 volcan.txt | sort | uniq -c",
            "devine-type apprends volcan.txt",
            "devine-type teste autres.txt",
            "observatoire biais ?",
            "observatoire mots",
            "tr ' ' '\\n' < histoire.txt | sort | uniq -c | sort -rn | head -5",
            "tr ' ' '\\n' < histoire.txt > mots.txt",
            "tail -n +2 mots.txt | paste -d ' ' mots.txt - | sort | uniq -c | sort -rn | head -5",
            "devine-mot suite ?",
            "devine-mot phrase ?",
            "observatoire perroquet ? ? ?",
            "observatoire esprit",
            "assistant questions",
            "wc -l exemples.txt",
            "echo \$((17 % 5))",
            "explique rm",
            "assistant fausses ? ?",
            "observatoire confier",
            "observatoire confier ? ? ? ? ? ?",
            "observatoire nuances",
            "observatoire nuances ? ? ? ? ?",
            "observatoire equipe",
            "observatoire decoupe ? ? ?",
            "observatoire consigne ?",
            "agent equipe",
            "ls copies | wc -l",
            "diff invites.txt liste.txt",
            "sh tests.sh",
            "wc -l < liste.txt > compte.txt",
            "agent bilan"
        )
        private val reponsesObs = listOf(
            Regex("echo \"[\\p{L}\\p{M}0-9 ,’'-]{0,68}creatures[.]txt[\\p{L}\\p{M}0-9 ,’'.-]{0,32}\" > mission[.]txt"),
            Regex("observatoire (?:oubli|piege) [\\p{L}\\p{M}0-9_-]{1,32}"),
            Regex("observatoire biais [0-9]"),
            Regex("observatoire consigne [a-zA-Z]"),
            Regex("observatoire decoupe [0-9](?: [0-9]){2}"),
            Regex("observatoire perroquet [vfVF](?: [vfVF]){2}"),
            Regex("observatoire confier [cgCG](?: [cgCG]){5}"),
            Regex("observatoire nuances [vfVF](?: [vfVF]){4}"),
            Regex("assistant fausses [0-9] [0-9]"),
            Regex("agent refuse [0-9]{1,2}"),
            Regex("devine-mot (?:suite|phrase) [\\p{L}\\p{M}]{1,32}")
        )
        private val CONTROLE = setOf(
            "controle alerte",
            "controle colis",
            "controle construire",
            "controle construire ? ? ? ?",
            "controle conteneurs",
            "controle cron",
            "controle cron \"? ? ? ? ?\"",
            "controle dependances",
            "controle depots",
            "controle distribution ?",
            "controle familles",
            "controle familles ? ? ? ? ?",
            "controle formats",
            "controle installer",
            "controle magasin",
            "controle ps",
            "controle rayons",
            "controle rayons ? ? ? ? ?",
            "controle reveils",
            "controle services",
            "controle tableau",
            "controle useradd ?",
            "echo \"*/15 * * * * echo RONDE >> ronde.log\" >> reveils.crontab",
            "tail -2 equipage.txt"
        )
        private val reponsesControle = listOf(
            Regex("controle cron \"(?![^\"]*[0-9]{3})[0-9*/,-]{1,15}(?: [0-9*/,-]{1,15}){4}\""),
            Regex("controle distribution [a-zA-Z0-9_-]{1,24}"),
            Regex("controle familles [dapDAP](?: [dapDAP]){4}"),
            Regex("controle useradd [a-zA-Z0-9_-]{1,16}"),
            Regex("controle construire [a-z]{1,20}(?: [a-z]{1,20}){3}"),
            Regex("controle rayons [pbdicPBDIC](?: [pbdicPBDIC]){4}"),
            Regex("kill [2-9][0-9]{3}")
        )
        private val MACHINERIE = setOf(
            "machines adulte",
            "machines conteneur",
            "machines vm",
            "du -sh .",
            "machines ferme",
            "machines energie",
            "tar czf sauvegarde.tar.gz collection.txt",
            "sha256sum sauvegarde.tar.gz > sauvegarde.sha256",
            "cp sauvegarde.tar.gz sauvegarde.sha256 ferme/disque_2/",
            "cp sauvegarde.tar.gz sauvegarde.sha256 ferme/loin/",
            "machines panne",
            "sha256sum -c sauvegarde.sha256",
            "tar xzf sauvegarde.tar.gz -C ../..",
            "machines monte",
            "machines monte ? ? ? ? ? ?",
            "machines demarre",
            "machines drapeau ?",
        )
        private val montageFinal = Regex("machines monte(?: [A-Za-z][0-9]){6}")
        private val drapeauFinal = Regex("machines drapeau TG[{][a-z]{1,16}-[a-f0-9]{8}[}]")
        private val SOMMET = setOf(
            "sommet fragile",
            "sh fragile.sh \"carnet de bord.txt\"",
            "echo \$?",
            "sed -i '2i set -euo pipefail' fragile.sh",
            "sh fragile.sh \"carnet de bord.txt\"; echo \$?",
            "sed -i 's/cp \$carnet/cp \"\$carnet\"/' fragile.sh",
            "sh fragile.sh",
            "sommet bivouac",
            "sh sale.sh",
            "ls brouillon.*",
            "sh bivouac.sh -n 3",
            "ls brouillon.* | wc -l",
            "sh bivouac.sh -x",
            "rm brouillon.*",
            "sommet journal",
            "head -5 journal.log",
            "grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2}' journal.log | wc -l",
            "grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}' journal.log | sort -u | wc -l",
            "sommet dates ?",
            "grep -cE 'ALERTE|ERREUR' journal.log",
            "grep -E '^[0-9-]{10} \\[(ALERTE|ERREUR)\\]' journal.log > alertes.txt",
            "sommet alertes ?",
            "sed -E 's/^([0-9]{4})-([0-9]{2})-([0-9]{2})/\\3\\/\\2\\/\\1/' alertes.txt",
            "sommet eboulis",
            "find eboulis -type f",
            "find eboulis -type f | xargs wc -c",
            "find eboulis -type f -print0 | xargs -0 wc -c | sort -nr | head -6",
            "sommet lourd ?",
            "echo \"pierres : \$(find eboulis -type f | wc -l)\"",
            "sommet casse",
            "sh -n casse.sh",
            "sommet ligne ?",
            "sed -i '6s/\$/; then/' casse.sh",
            "sh -n casse.sh && sh casse.sh",
            "sh boucle.sh",
            "sh -x boucle.sh",
            "sommet bug ?",
            "sed -i 's/totl=/total=/' boucle.sh && sh boucle.sh",
            "sommet strace",
            "sommet boussole",
            "sh boussole.sh --help",
            "sh boussole.sh -c ? -p ?",
            "sommet arrivee ?",
            "grep --help | grep -- '-o'",
            "sommet ctf",
            "grep -oE 'fragment1=[a-z]+' ctf/registre.log",
            "find ctf -name '*.frag' -print0 | xargs -0 cat",
            "sh ctf/porte.sh --help",
            "sh ctf/porte.sh -k ?",
            "sommet drapeau ?",
            "sommet defi",
            "badges grades",
            "sommet records",
            "wc -l alertes.txt",
        )
        private val nombreSommet = Regex("sommet (?:dates|alertes) [0-9]{1,3}")
        private val pierreSommet = Regex("sommet lourd [a-zA-Z]{1,16}(?: [a-zA-Z]{1,16})?(?:[.]txt)?")
        private val reponsesGuide = listOf(
            Regex("sh ctf/porte[.]sh -k [a-z]{1,20}"),
            Regex("sommet drapeau (?:TG[{][a-z]{1,20}(?:-[a-z]{1,20}){2}[}]|[a-z]{1,20}(?:-[a-z]{1,20}){2})"),
            Regex("sommet ligne [0-9]{1,3}"),
            Regex("sommet bug [$]?[A-Za-z_][A-Za-z0-9_]{0,15}"),
            Regex("sh boussole[.]sh -c (?:nord|sud|est|ouest) -p [1-9]"),
            Regex("sommet arrivee [a-z]{1,16}(?:-[a-z]{1,16}){0,2}")
        )
        fun modeleSommet(s: String) = s in SOMMET || nombreSommet.matches(s) || pierreSommet.matches(s) ||
            reponsesGuide.any { it.matches(s) }

        fun modeleMachinerie(s: String) = s in MACHINERIE || montageFinal.matches(s) || drapeauFinal.matches(s)

        fun modeleControle(s:String) = s in CONTROLE || reponsesControle.any { it.matches(s) }

        private val GUILDE = setOf(
            "dd if=image_linux_exemple.iso of=cle_usb.img bs=64k",
            "diff .origine/fr.txt langues/fr.txt",
            "grep -rl \"faim\" code_du_jeu/pc/tg",
            "grep -rn \"def etat_de\" code_du_jeu/pc/tg",
            "guilde certificat",
            "guilde cle",
            "guilde compiler",
            "guilde contribution",
            "guilde copie",
            "guilde depot",
            "guilde disque ?",
            "guilde disques",
            "guilde faim ?",
            "guilde fusion",
            "guilde gcc",
            "guilde gratuit",
            "guilde gratuit ? ? ? ?",
            "guilde libertes",
            "guilde libertes ? ? ? ?",
            "guilde licence ?",
            "guilde licence terminagotchi",
            "guilde piece",
            "guilde sauver",
            "guilde stl",
            "guilde trou ? ?",
            "guilde volume ?",
            "head -3 porte_cle.stl",
            "head -40 code_du_jeu/pc/tg/satiete.py",
            "head code_du_jeu/LICENSE",
            "ls -R code_du_jeu",
            "sed -i 's/?/?/' langues/fr.txt",
            "sha256sum -c image_linux_exemple.iso.sha256",
            "sha256sum image_linux_exemple.iso",
            "sha256sum image_linux_exemple.iso cle_usb.img"
        )
        private val reponsesGuilde = listOf(
            Regex("guilde libertes [0-3](?: [0-3]){3}"),
            Regex("guilde gratuit [lLpP](?: [lLpP]){3}"),
            Regex("guilde licence [a-z0-9]{1,24}"),
            Regex("guilde faim [a-z]{1,24}(?:[.]py)?"),
            Regex("guilde trou [0-9]{1,3} [0-9]{1,3}"),
            Regex("guilde volume [0-9]{1,7}"),
            Regex("guilde disque (?:sd[ab]1?|nvme0n1(?:p[12])?)"),
            Regex("sed -i 's/[a-zé]{1,24}/[a-zé]{1,24}/' langues/fr[.]txt")
        )
        fun modeleGuilde(s:String) = s in GUILDE || reponsesGuilde.any { it.matches(s) }

        private val TEMPS = setOf(
            "echo \"*.tmp\" > .gitignore",
            "echo \"Jour 1\" > chronique.txt",
            "echo \"Jour 2 : un reve\" >> chronique.txt",
            "echo \"Jour 2 : une balade\" >> chronique.txt",
            "echo \"Temps\" > mot.txt",
            "echo \"gribouillis\" >> grimoire.txt",
            "find . -type f -newer repere.txt",
            "git add chronique.txt",
            "git cat-file -p HEAD",
            "git checkout ?~1 -- grimoire.txt",
            "git clone . ../copie_de_mon_ami",
            "git commit -am \"La balade\"",
            "git commit -am \"Le reve\"",
            "git commit -am \"Retrouve la formule secrete\"",
            "git commit -am \"Reunit les deux histoires\"",
            "git commit -m \"Jour 1\"",
            "git config user.email \"apprenti@temps.invalid\"",
            "git config user.name \"Apprenti du Temps\"",
            "git diff",
            "git hash-object mot.txt",
            "git init -b main album",
            "git log --oneline",
            "git log --oneline --graph",
            "git log --oneline -S secret",
            "git merge reve",
            "git pull ../copie_de_mon_ami",
            "git remote -v",
            "git restore grimoire.txt",
            "git show ?",
            "git status",
            "git switch -c reve",
            "git switch main",
            "printf 'blob 6\\0temps\\n' | sha1sum",
            "sed -i '/^[<=>]\\{7\\}/d' chronique.txt",
            "temps album",
            "temps ami",
            "temps bateau",
            "temps bilan",
            "temps branches",
            "temps empreintes",
            "temps grimoire",
            "temps partage",
            "temps perdu ?",
            "touch brouillon.tmp"
        )
        private val revisionTemps = Regex("(?:(?:git show|temps perdu) [a-fA-F0-9]{4,40}|git checkout [a-fA-F0-9]{4,40}~1 -- grimoire[.]txt)")
        fun modeleTemps(s:String) = s in TEMPS || revisionTemps.matches(s)

        fun modeleObservation(s:String) = s in OBSERVATOIRE || reponsesObs.any { it.matches(s) }

        private val ONDES = setOf(
            "ondes onde",
            "ondes onde lora",
            "echo \$((300000000 / 2400000))",
            "ondes longueur ?",
            "ondes mur",
            "ondes traverse ?",
            "ondes canaux",
            "ondes voisins",
            "ondes radios",
            "ondes spectre",
            "ondes regle",
            "ondes regle ? ? ? ? ? ?",
            "ondes libre",
            "ondes libre ? ? ? ? ? ?",
            "ondes lora",
            "echo \$((4096 * 1000000 / 125000))",
            "ondes temps",
            "ondes vallee",
            "ondes vallee ?",
            "echo \$((3600 * 1 / 100))",
            "ondes messages ?",
            "ondes passerelle",
            "ondes maillage",
            "ondes choix",
            "ondes choix ? ? ? ?",
            "mesh-route",
            "mesh-envoie feu \"bonjour\"",
            "mesh-coupe roche",
            "mesh-route feu",
            "mesh-coupe -r",
            "ondes defi",
            "mesh-coupe ?",
            "mesh-envoie ? \"SOS\"",
            "ondes adulte",
            "ondes noeud",
            "ondes ecoute",
            "ondes avions",
            "grep -o '\"temperature_C\": [-0-9.]*' capteurs_exemple.json",
            "ondes anonyme"
        )
        private const val RELAIS = "(?:camp|racine|plante|eau|roche|ciel|poison|glace|feu|machine|ombre)"
        private val reponsesOndes = listOf(
            Regex("ondes longueur(?: [0-9]{1,4}(?:[.,][0-9]{1,6})?(?: ?(?:mm|cm|m|metres?|meters?))?)?"),
            Regex("ondes traverse(?: (?:lora|wifi24|wifi5|wifi|fm|gps|5g))?"),
            Regex("ondes regle [A-Fa-f](?: [A-Fa-f]){5}"),
            Regex("ondes libre [lrLR](?: [lrLR]){5}"),
            Regex("ondes choix [pmPM](?: [pmPM]){3}"),
            Regex("ondes vallee (?:SF|sf)?[0-9]{1,2}"),
            Regex("ondes messages(?: [0-9]{1,6})?"),
            Regex("mesh-coupe $RELAIS"),
            Regex("mesh-envoie $RELAIS \"SOS\"")
        )
        fun modeleOndes(s:String) = s in ONDES || reponsesOndes.any { it.matches(s) }

        private val ROBOTS = setOf(
            "echo 1 > robot/led",
            "atelier robot",
            "echo 0 > robot/led",
            "atelier grille",
            "echo avance > robot/moteur",
            "atelier pas",
            "atelier ou ?",
            "echo droite > robot/moteur",
            "atelier cases ?",
            "atelier logique",
            "[ 5 -lt 10 ] && echo vrai || echo faux",
            "d=\$(cat robot/capteur_distance); if [ \"\$d\" -lt 10 ]; then echo obstacle; else echo libre; fi",
            "atelier verite",
            "atelier verite ? ? ? ?",
            "atelier choix",
            "atelier choix ? ? ?",
            "for i in 1 2 3; do cat robot/capteur_distance; sleep 1; done",
            "cp cerveau_exemple.sh cerveau.sh",
            "atelier essai",
            "for i in \$(seq 10); do sh cerveau.sh; atelier pas; done",
            "edite cerveau.sh",
            "atelier defi",
            "for i in \$(seq 20); do sh cerveau.sh; atelier pas; done",
            "atelier pi",
            "atelier gpio",
            "atelier autonome",
            "tail -5 robot/journal.txt",
            "atelier embarque",
            "atelier reflexe",
            "atelier reflexe ?",
            "atelier arduino",
            "atelier lampe",
            "atelier vibration",
            "atelier batterie",
            "atelier telephone"
        )
        private val reponseRobot = Regex("atelier (?:ou [0-9]{1,2} [0-9]{1,2}|(?:cases|reflexe) [0-9]{1,4}|verite [01](?: [01]){3}|choix (?:et|ou|non|and|or|not)(?: (?:et|ou|non|and|or|not)){2})")
        private val regleRobot = Regex("edite cerveau[.]sh (?:droite|avance) (?:droite|avance)")
        fun modeleRobot(s: String) = s in ROBOTS || reponseRobot.matches(s) || regleRobot.matches(s)

        private val FORGE = setOf(
            "forge serpent",
            "forge erreur ?",
            "forge apercu",
            "forge jeu",
            "seq 1 10 | sh mon_jeu/devinette.sh",
            "echo 'for s in 1 2 3; do mkdir -p mon_jeu/donjon/salle_\$s; done' > donjon.sh",
            "sh donjon.sh",
            "echo \"Le trésor est ici !\" > mon_jeu/donjon/salle_3/tresor.txt",
            "forge carte \"La grotte de Pixel\"",
            "find mon_jeu",
            "forge site",
            "echo '<h1>Bienvenue chez Pixel</h1>' > site/index.html",
            "echo '<p>Ici vit ma créature. Elle adore les cabanes.</p>' >> site/index.html",
            "echo 'h1 { color: orange; }' > site/style.css",
            "echo '<link rel=\"stylesheet\" href=\"style.css\">' >> site/index.html",
            "forge serveur",
            "curl localhost:8642",
            "forge serveur stop",
            "forge publier",
            "forge multimedia",
            "forge exif multimedia/photo_exemple.jpg",
            "forge appareil ?",
            "forge nettoie multimedia/photo_exemple.jpg",
            "forge bilan",
            "forge recette",
            "echo '#!/bin/sh' > cabane.sh",
            "echo 'mkdir -p cabane' >> cabane.sh",
            "echo 'touch cabane/porte.txt cabane/toit.txt' >> cabane.sh",
            "sh cabane.sh",
            "forge boites",
            "nom=Pixel; echo \"Bonjour \$nom\"",
            "echo 'echo \"Bonjour \$1 !\"' > salut.sh",
            "sh salut.sh Léa",
            "echo 'echo \"Tu as donné \$# prénoms.\"' >> salut.sh",
            "sh salut.sh Léa Tom Sam",
            "echo 'read prenom' > question.sh && echo 'echo \"Salut \$prenom !\"' >> question.sh",
            "echo Léa | sh question.sh",
            "forge aiguillage",
            "ls fantome; echo \$?",
            "forge code ?",
            "if [ -f cabane/porte.txt ]; then echo \"La porte est là !\"; fi",
            "for i in 1 2 3; do echo \"Tour \$i\"; done",
            "for i in \$(seq 1 10); do mkdir -p village/cabane_\$i; done",
            "ls village | wc -l",
            "n=3; while [ \$n -gt 0 ]; do echo \$n; n=\$((n - 1)); done",
            "forge tours ?"
        )
        private val pids = Regex("kill [0-9]{4} [0-9]{4}")
        private val objet = Regex("echo [a-z]{1,24} > altere[.]txt")
        private val solution = Regex("forge (code|tours)(?: [0-9]{1,3})?")
        fun modeleGarde(s: String): String? = when {
            s in GARDE -> s
            pids.matches(s) -> "kill ?"
            objet.matches(s) -> "echo ? > altere.txt"
            else -> null
        }
        private val motForge = Regex("forge (erreur|appareil)(?: [A-Za-z]{1,32})?")
        private val titreForge = Regex("forge carte \"[\\p{L}0-9][\\p{L}0-9 -]{0,39}\"")
        fun modeleForge(s: String) = s in FORGE || solution.matches(s) || motForge.matches(s) || titreForge.matches(s)
        private val DOCUMENTS = setOf(
            "citadelle vague", "chmod 600 secrets_du_pont_levis.txt",
            "rev message_brouille.txt",
            "find ~/terrain_terminagotchi -name \"fragment*\"",
            "cat coeur/.porte_secrete/fragment_1.txt grenier/fragment_2.txt tour/fragment_3.txt > coeur/coeur_repare.txt",
            "chmod 444 coeur/coeur_repare.txt",
            "grep -rl ABYSSOR ~/terrain_terminagotchi | wc -l",
            "chmod 600 coffre.txt",
            "chmod u+x ronde.sh",
            "grep veilleurs groupes.txt",
            "citadelle chown sentinelle:veilleurs tour_de_guet.txt",
            "umask",
            "(umask 077; touch carnet_secret.txt)",
            "citadelle masque 077",
            "tail -n 5 journaux/acces.log",
            "grep -c ECHEC journaux/acces.log",
            "grep ECHEC journaux/acces.log | cut -d \" \" -f 4 | sort | uniq -c | sort -n",
            "find . -name \"*.glitch\"",
            "find . -newer repere.txt",
            "find . -name \"*.glitch\" -delete",
            "collection --csv > collection.csv",
            "head -3 collection.csv",
            "wc -l collection.csv",
            "donnees trier",
            "sort especes.txt | uniq -c | sort -rn | head -3",
            "sort -nr forces.txt | head -3 > top3.txt",
            "donnees colonnes",
            "head -1 collection.csv | tr ',' '\\n'",
            "cut -d, -f2 collection.csv | tail -n +2 | sort | uniq -c",
            "cut -d, -f10 collection.csv | grep -c 1",
            "cut -d, -f1 collection.csv > noms.txt && cut -d, -f2 collection.csv > types.txt",
            "paste -d: noms.txt types.txt | head -5"
        )
        private val REPONSES_DOCUMENTS = listOf(
            Regex("""echo (?:[?]|[0-9]{1,3}) > coeur/reponse[.]txt"""),
            Regex("""echo (?:[?]|[0-9]{1,3}(?:[.][0-9]{1,3}){3}) > intrus[.]txt"""),
            Regex("""donnees (?:combien|shiny) (?:[?]|[0-9]{1,4})""")
        )
        // Aucune saisie libre de domaine, de destinataire ou de message.
        private val TOUR = setOf("ping -c 3 example.com", "web example.com", "lampe on", "lampe off",
            "vibre 300", "batterie", "applis", "ouvre parametres", "web wikipedia.org", "carte tour eiffel",
            "dis bonjour", "partage coucou", "sms Pixou coucou")
        fun modeleTour(s: String) = s in TOUR

        private val CARTES = setOf("echo bonjour | base64", "base64 -d messages/message_1.txt",
            "xxd -r -p messages/message_2.txt", "crypte demasque")
        val fresques = mapOf(
            "cr2" to listOf("crypte avance", "crypte recule", "crypte demi", "crypte fresque", "crypte etoiles ?"),
            "cr3" to listOf("crypte empreinte 1", "crypte empreinte 2", "crypte compare", "crypte sceau ?")
        )
        fun modeleFresque(s: String): String? = when {
            s.length == 16 && s.startsWith("crypte etoiles ") && s.last() in '1'..'5' -> "crypte etoiles ?"
            s.length == 14 && s.startsWith("crypte sceau ") && s.last() in '1'..'3' -> "crypte sceau ?"
            fresques.values.any { s in it } -> s
            else -> null
        }
        val accords = mapOf(
            "cr4" to listOf("secret","pression","aide","alerte"),
            "cr5" to listOf("coffre","partage","attente","refus"),
            "cr6" to listOf("dessin","accord","public","retrait","copie","erreur","soutien"),
            "cr7" to listOf("sac","possible","suite","certain"),
            "cr8" to listOf("promesse","preuve"),
            "cr9" to listOf("date","source","compte"),
            "cr10" to listOf("origine","citation","contexte","omission","rumeur","correction","nuance"),
            "cr11" to listOf("temoins","doublon","ecart","bilan"),
            "cr12" to listOf("croquis","essai","auteur","merite"),
            "cr13" to listOf("invitation","limite","marque","doute"),
            "cr14" to listOf("vitrine","etiquette","pause","hommage")
        )
        private val choixSphinx = accords.values.flatten().flatMap { mot ->
            listOf("?", "1", "2").map { "crypte $mot $it" }
        }.toSet()
        fun modeleAccord(s: String) = s in choixSphinx
        fun modeleCarte(s: String) = s in CARTES || modeleAccord(s) || modeleFresque(s) != null

        private val LETTRES = setOf(
            "openssl enc -aes-256-cbc -pbkdf2 -in lettre.txt -out lettre.enc -pass pass:licorne-violette-exemple",
            "openssl enc -d -aes-256-cbc -pbkdf2 -in lettre.enc -pass pass:mauvaise-cle",
            "openssl enc -d -aes-256-cbc -pbkdf2 -in lettre.enc -pass pass:licorne-violette-exemple",
            "diff vraie_lettre.txt lettre_du_facteur.txt", "curl -s http://localhost:8042/courrier", "citadelle facteur")
        private val choixFacteur = Regex("citadelle facteur(?: [1-6]){3}")
        fun modeleLettre(s: String): String? = when {
            s in LETTRES -> s
            s == "citadelle facteur ? ? ?" || choixFacteur.matches(s) -> "citadelle facteur ? ? ?"
            else -> null
        }

        // Aucun argument libre pour la leçon de phrase de passe.
        private val LEXIQUE = setOf("wc -l mots.txt", "shuf -n 4 mots.txt", "citadelle force")
        fun modeleLexique(s: String) = s in LEXIQUE

        private val BOITES = setOf("citadelle boites", "grep -r \"TG{\" boites/enumeration",
            "grep -r \"TG{\" boites/droits", "find boites/droits -perm -o+w",
            "grep -r mot_de_passe boites/secrets", "citadelle drapeau ?",
            "chmod o-rwx boites/enumeration/.cave_oubliee", "chmod o-rwx boites/droits/*",
            "rm boites/secrets/.historique_fictif", "citadelle rotation secrets",
            "citadelle inspecteur enumeration", "citadelle inspecteur droits", "citadelle inspecteur secrets")
        private val jetonBoite = Regex("citadelle drapeau TG[{](enumeration|droits|secrets)-(entree|donjon)-[0-9a-f]{8}[}]")
        fun modeleBoite(s: String): String? = when {
            s in BOITES -> s
            jetonBoite.matches(s) -> "citadelle drapeau ?"
            else -> null
        }

        fun modeleDocument(s: String) = s.length <= 128 && (s in DOCUMENTS || modeleBoite(s) != null || modeleLexique(s) || modeleLettre(s) != null || modeleCarte(s) || modeleTour(s) || modeleSommet(s) || modeleMachinerie(s) || modeleControle(s) || modeleGuilde(s) || modeleTemps(s) || modeleObservation(s) || modeleOndes(s) || modeleRobot(s) || modeleForge(s) || modeleGarde(s) != null || modeleLabo(s) != null || REPONSES_DOCUMENTS.any { it.matches(s) })

        private val RECETTES = setOf(
            "echo 'echo \"Miam !\"' > miam.sh",
            "sh miam.sh",
            "echo 'miam() { echo \"Miam !\"; }' >> ~/.tgrc",
            "miam",
            "for i in 1 2 3; do echo \"Miam \$i\"; done",
            "if [ -f miam.sh ]; then echo oui; else echo non; fi",
            "apercu",
            "edite carte.txt",
            "edite reglages.txt"
        )
        private val edition = Regex("""edite (?:carte[.]txt [0-9] [0-9]|reglages[.]txt vie=[0-9])""")
        fun modeleRecette(s: String) = s in RECETTES || edition.matches(s)

        fun locale(ligne: String): Boolean {
            val texte = ligne.trim()
            val cle = texte.lowercase()
            if (modeleDocument(texte) || modeleRecette(texte)) return true
            if (modelePoste(cle)) return (cassePoste[cle] ?: texte) == texte
            return modelePort(cle) || cle in LECTURES || cle in setOf("aile bibliotheque", "aile grenier",
                "aile cave", "aile port", "aile machines", "aile dortoir", "aile machinerie", "aile controle",
                "aile crypte", "aile tour", "aile telephone", "aile sommet", "aile guilde", "aile temps", "aile observatoire", "aile ondes", "aile robots", "aile forge", "aile atelier", "aile coeur", "aile citadelle", "aile donnees")
        }

        val ROSE = 0xFFFF87FF.toInt()
        val BLEU = 0xFF87AFFF.toInt()
        val JAUNE = 0xFFFFD787.toInt()
        val VERT = 0xFF87FFAF.toInt()
        val ORANGE = 0xFFFFAF5F.toInt()
        val CREATURE = setOf("caresse", "danse", "parle", "joue", "devine", "etat", "renomme", "envies", "envie", "satiete", "vacances",
            "album", "gouts", "goûts")
        val TELEPHONE = setOf("applis", "ouvre", "web", "carte", "appelle", "sms", "partage", "lampe", "vibre",
            "batterie", "dis", "reglages")
    }
}

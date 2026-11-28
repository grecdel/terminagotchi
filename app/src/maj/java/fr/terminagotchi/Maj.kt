package fr.terminagotchi

import android.app.Activity
import android.app.AlertDialog
import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import java.io.File
import java.io.FileNotFoundException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * La mise à jour depuis l'appli (versions stables de GitHub seulement ; la version F-Droid et les essais ont
 * app/src/sansmaj/…/Maj.kt, qui ne fait rien).
 *
 * LA PROMESSE DU JEU RESTE VRAIE : la recherche est COUPÉE PAR DÉFAUT. L'appli la propose une seule fois (« Chercher
 * les nouvelles versions du jeu sur internet ? Rien d'autre n'est envoyé. »), puis ☰ › Réglages › Mises à jour (ou
 * `maj on`, `maj off`, `maj chercher`). Jamais pendant le mode classe.
 * Ce qui part quand on a dit oui : une lecture de la page publique des versions du projet (GitHub), sans compte ni
 * identifiant ; l'en-tête « User-Agent » dit seulement « terminagotchi-maj ». Une fois par jour au plus, 4 s au plus,
 * hors de l'écran ; sans réseau, rien n'est dit.
 *
 * Avant d'installer : signature Ed25519 du manifeste (clé publique MajCle.kt), version STRICTEMENT plus récente,
 * taille et empreinte SHA-256 du fichier, et le fichier est bien notre appli dans cette version. Puis l'installeur
 * d'Android est ouvert (il demande toujours l'accord ; la première fois, il demande aussi d'autoriser Terminagotchi
 * à installer des applis). Tant que la clé publique est vide ou que le manifeste n'est pas signé : seulement le lien.
 * Logique pure et vecteurs : MajLogique.kt.
 */
object Maj {
    const val DISPONIBLE = true
    const val PAGE = "https://github.com/grecdel/terminagotchi/releases/latest"
    private const val URL_MANIFESTE = "https://github.com/grecdel/terminagotchi/releases/latest/download/maj.json"
    private const val URL_FICHIERS = "https://github.com/grecdel/terminagotchi/releases/download/v"
    private const val AGENT = "terminagotchi-maj"        // rien de personnel : ni téléphone, ni version, ni identifiant
    private const val DELAI = 4000
    private const val DELAI_FICHIER = 30000
    private const val INTERVALLE = 24 * 3600 * 1000L     // une recherche automatique par jour au plus
    const val MIME = "application/vnd.android.package-archive"

    @Volatile private var occupe = false                 // une recherche ou un téléchargement est en route
    private var questionPosee = false                    // la question n'est montrée qu'une fois par ouverture de l'appli

    private fun prefs(ctx: Context) = ctx.getSharedPreferences("maj", Context.MODE_PRIVATE)

    fun version(ctx: Context): String = try {
        ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: ""
    } catch (e: Exception) { "" }

    private fun enClasse(jeu: Jeu): Boolean = try {
        jeu.existe && (Sons.classe(jeu) || Seances.e(jeu) != null)
    } catch (e: Exception) { false }

    private fun reglee(ctx: Context) = prefs(ctx).getBoolean("active", false)

    private fun regler(ctx: Context, on: Boolean): String {
        prefs(ctx).edit().putBoolean("active", on).putBoolean("demande", true).apply()
        return t(if (on) "ui.maj.on" else "ui.maj.off")
    }

    fun ligneReglage(ctx: Context): String = t("ui.maj.reg", "etat" to t(if (reglee(ctx)) "ui.reg.oui" else "ui.reg.non"))

    // ---------------------------------------------------------------- internet (seulement ici, hors de l'écran)
    private fun ouvrir(adresse: String, delai: Int): HttpURLConnection {
        require(adresse.startsWith("https://"))
        val c = URL(adresse).openConnection() as HttpURLConnection   // les redirections restent en https
        c.connectTimeout = delai
        c.readTimeout = delai
        c.instanceFollowRedirects = true
        c.useCaches = false
        c.setRequestProperty("User-Agent", AGENT)
        c.setRequestProperty("Accept", "*/*")
        return c
    }

    private fun lire(adresse: String, maxi: Int): ByteArray? = try {
        val c = ouvrir(adresse, DELAI)
        try {
            if (c.responseCode != 200) null else c.inputStream.use { flux ->
                val sortie = java.io.ByteArrayOutputStream()
                val bloc = ByteArray(8192)
                while (sortie.size() <= maxi) {
                    val n = flux.read(bloc)
                    if (n < 0) break
                    sortie.write(bloc, 0, n)
                }
                if (sortie.size() > maxi) null else sortie.toByteArray()
            }
        } finally { c.disconnect() }
    } catch (e: Exception) { null }

    /** Regarde la dernière version publiée (bloquant : à appeler hors de l'écran). « hors_ligne » sans réponse. */
    private fun chercher(ctx: Context): MajLogique.Resultat {
        val manifeste = lire(URL_MANIFESTE, MajLogique.MAX_MANIFESTE) ?: return MajLogique.Resultat("hors_ligne")
        val sig = if (MajCle.CLE_PUBLIQUE.isEmpty()) null else lire("$URL_MANIFESTE.sig", 512)?.toString(Charsets.US_ASCII)
        val r = MajLogique.decider(version(ctx), manifeste, sig, MajCle.CLE_PUBLIQUE, "android")
        val e = prefs(ctx).edit().putLong("derniere", System.currentTimeMillis())
        when (r.etat) {
            "verifiee", "lien" -> e.putString("connue", r.version)
            "a_jour" -> e.putString("connue", "")
        }
        e.apply()
        return r
    }

    fun fichier(ctx: Context) = File(File(ctx.cacheDir, "maj"), "terminagotchi.apk")

    /** Télécharge l'APK d'un résultat « verifiee », vérifie taille + SHA-256, puis que c'est bien notre appli dans
     *  cette version. Renvoie le fichier, ou null (rien n'est gardé si quoi que ce soit cloche). */
    private fun telecharger(ctx: Context, r: MajLogique.Resultat): File? {
        val f = r.fichier ?: return null
        if (r.etat != "verifiee") return null
        val final = fichier(ctx)
        val partiel = File(final.parentFile, "partiel-" + final.name)   // finit par .apk : lisible par getPackageArchiveInfo
        return try {
            final.parentFile?.mkdirs()
            final.delete()
            val c = ouvrir(URL_FICHIERS + r.version + "/" + f.nom, DELAI_FICHIER)
            val md = MessageDigest.getInstance("SHA-256")
            var recu = 0L
            try {
                if (c.responseCode != 200) throw java.io.IOException("réponse")
                c.inputStream.use { flux ->
                    partiel.outputStream().use { sortie ->
                        val bloc = ByteArray(64 * 1024)
                        while (true) {
                            val n = flux.read(bloc)
                            if (n < 0) break
                            recu += n
                            if (recu > f.taille) throw java.io.IOException("trop gros")   // plus gros qu'annoncé : on arrête
                            md.update(bloc, 0, n)
                            sortie.write(bloc, 0, n)
                        }
                    }
                }
            } finally { c.disconnect() }
            val sha = md.digest().joinToString("") { "%02x".format(it) }
            if (recu != f.taille || sha != f.sha256) throw java.io.IOException("empreinte")
            val info = ctx.packageManager.getPackageArchiveInfo(partiel.path, 0)
            if (info == null || info.packageName != ctx.packageName || info.versionName != r.version) throw java.io.IOException("appli")
            if (!partiel.renameTo(final)) throw java.io.IOException("rangement")
            final
        } catch (e: Exception) {
            partiel.delete()
            final.delete()
            null
        }
    }

    /** Ouvre l'installeur d'Android sur le fichier vérifié (il demande toujours l'accord de la personne). */
    private fun installer(act: Activity): Boolean = try {
        act.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(MajFournisseur.URI, MIME)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK))
        true
    } catch (e: Exception) { false }

    private fun ouvrirPage(act: Activity) {
        try { act.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(PAGE))) } catch (e: Exception) { }
    }

    // ---------------------------------------------------------------- ce que la personne voit
    private fun surEcran(act: Activity, f: () -> Unit) {
        act.runOnUiThread {
            try { if (!act.isFinishing && !act.isDestroyed) f() } catch (e: Exception) { }
        }
    }

    private fun enFond(f: () -> Unit) {
        if (occupe) return
        occupe = true
        Thread {
            try { f() } catch (e: Exception) { } finally { occupe = false }
        }.start()
    }

    private fun texte(ctx: Context, r: MajLogique.Resultat): String = when (r.etat) {
        "hors_ligne" -> t("ui.maj.hors_ligne")
        "refusee", "illisible" -> t("ui.maj.refusee")
        "a_jour" -> t("ui.maj.a_jour", "version" to version(ctx))
        "lien" -> t("ui.maj.nouvelle", "version" to r.version) + "\n" + t("ui.maj.lien", "lien" to PAGE)
        else -> t("ui.maj.nouvelle", "version" to r.version)
    }

    /** « Nouvelle version disponible » : Installer / Plus tard (vérifiée), ou Ouvrir la page / Plus tard (lien seul). */
    private fun proposer(act: Activity, r: MajLogique.Resultat, dire: (String) -> Unit) {
        prefs(act).edit().putString("vue", r.version).apply()
        val b = AlertDialog.Builder(act).setTitle(t("ui.maj.nouvelle", "version" to r.version))
            .setNegativeButton(t("ui.maj.bouton.plus_tard"), null)
        if (r.etat == "verifiee") {
            b.setMessage(t("ui.maj.installer.question", "version" to r.version) + "\n\n" + t("ui.maj.android"))
                .setPositiveButton(t("ui.maj.bouton.installer")) { _, _ -> telechargerPuisInstaller(act, r, dire) }
        } else {
            b.setMessage(t("ui.maj.lien", "lien" to PAGE))
                .setPositiveButton(t("ui.maj.bouton.page")) { _, _ -> ouvrirPage(act) }
        }
        try { b.show() } catch (e: Exception) { dire(texte(act, r)) }
    }

    private fun telechargerPuisInstaller(act: Activity, r: MajLogique.Resultat, dire: (String) -> Unit) {
        dire(t("ui.maj.telecharge", "version" to r.version))
        enFond {
            val f = telecharger(act.applicationContext, r)
            surEcran(act) {
                if (f == null) dire(t("ui.maj.echec"))
                else {
                    dire(t("ui.maj.verifiee"))
                    if (!installer(act)) dire(t("ui.maj.echec"))
                }
            }
        }
    }

    /** « Chercher maintenant » : une recherche demandée par la personne (le résultat est toujours dit). */
    private fun chercherMaintenant(act: Activity, jeu: Jeu, dire: (String) -> Unit, puisInstaller: Boolean = false) {
        if (enClasse(jeu)) { dire(t("ui.maj.classe")); return }
        enFond {
            val r = chercher(act.applicationContext)
            surEcran(act) {
                when {
                    r.etat == "verifiee" && puisInstaller -> telechargerPuisInstallerApres(act, r, dire)
                    r.etat == "verifiee" || r.etat == "lien" -> proposer(act, r, dire)
                    else -> dire(texte(act, r))
                }
            }
        }
    }

    /** (la recherche vient de finir : le fil « occupé » se libère juste après, on enchaîne donc depuis l'écran) */
    private fun telechargerPuisInstallerApres(act: Activity, r: MajLogique.Resultat, dire: (String) -> Unit) {
        act.window.decorView.postDelayed({ telechargerPuisInstaller(act, r, dire) }, 200)
    }

    /** ☰ › Réglages › Mises à jour. */
    fun reglages(act: Activity, jeu: Jeu, dire: (String) -> Unit) {
        val on = reglee(act)
        val lignes = mutableListOf(t("ui.maj.version", "version" to version(act)), ligneReglage(act), "", t("ui.maj.question.detail"))
        if (enClasse(jeu)) lignes.add(t("ui.maj.classe"))
        try {
            AlertDialog.Builder(act).setTitle("🆕 " + t("ui.maj.titre")).setMessage(lignes.joinToString("\n"))
                .setPositiveButton(t(if (on) "ui.maj.bouton.couper" else "ui.maj.bouton.activer")) { _, _ -> dire(regler(act, !on)) }
                .setNeutralButton(t("ui.maj.bouton.chercher")) { _, _ -> chercherMaintenant(act, jeu, dire) }
                .setNegativeButton("OK", null).show()
        } catch (e: Exception) { dire(lignes.joinToString("\n")) }
    }

    /** La commande `maj [on|off|chercher|installer]` du terminal du jeu. */
    fun commande(act: Activity, jeu: Jeu, mot: String?, dire: (String) -> Unit): String = when (mot) {
        "on", "oui" -> regler(act, true)
        "off", "non" -> regler(act, false)
        "chercher", "cherche", "maintenant" -> { chercherMaintenant(act, jeu, dire); "" }
        "installer", "installe" -> { chercherMaintenant(act, jeu, dire, puisInstaller = true); "" }
        else -> "🆕 " + t("ui.maj.titre") + "\n" + t("ui.maj.version", "version" to version(act)) + "\n" + ligneReglage(act) +
            (if (enClasse(jeu)) "\n" + t("ui.maj.classe") else "") + "\n" + t("ui.maj.aide.tel")
    }

    /**
     * À l'ouverture de l'appli (TerminalActivity.onResume) :
     *  - la question, UNE seule fois, quand une créature a déjà éclos (jamais pendant l'intro ni en mode classe) ;
     *  - si la recherche est permise : une recherche par jour au plus, hors de l'écran ; une nouvelle version est
     *    annoncée une fois (ensuite : Réglages › Mises à jour). Sans réseau : rien n'est dit.
     */
    fun auLancement(act: Activity, jeu: Jeu, dire: (String) -> Unit) {
        try {
            if (!jeu.existe || Intro.enCours(jeu) || enClasse(jeu)) return
            val p = prefs(act)
            fichier(act).let { f ->                          // un vieux téléchargement ne reste pas (un jour au plus)
                if (!occupe && f.isFile && System.currentTimeMillis() - f.lastModified() > INTERVALLE) f.delete()
            }
            if (!p.getBoolean("demande", false)) {
                if (questionPosee || !Intro.eclos(jeu)) return
                questionPosee = true
                AlertDialog.Builder(act).setTitle("🆕 " + t("ui.maj.titre"))
                    .setMessage(t("ui.maj.question") + "\n\n" + t("ui.maj.question.detail"))
                    .setPositiveButton(t("ui.reg.oui")) { _, _ -> dire(regler(act, true)); auLancement(act, jeu, dire) }
                    .setNegativeButton(t("ui.reg.non")) { _, _ -> dire(regler(act, false)) }
                    .setCancelable(true).show()
                return
            }
            if (!reglee(act) || System.currentTimeMillis() - p.getLong("derniere", 0L) in 0 until INTERVALLE) return
            p.edit().putLong("derniere", System.currentTimeMillis()).apply()   // même sans réponse : pas avant demain
            val ctx = act.applicationContext
            enFond {
                val r = chercher(ctx)
                if ((r.etat == "verifiee" || r.etat == "lien") && r.version != p.getString("vue", "")) {
                    surEcran(act) { proposer(act, r, dire) }
                }
            }
        } catch (e: Exception) { }
    }
}

/**
 * Prête à l'installeur d'Android, en lecture seule, le seul fichier de la mise à jour (cache/maj/terminagotchi.apk),
 * et seulement à qui l'appli vient d'en donner le droit (grantUriPermissions, jamais exporté). Écrit ici pour ne
 * dépendre d'aucune bibliothèque (pas d'AndroidX dans l'appli).
 */
class MajFournisseur : ContentProvider() {
    companion object {
        const val AUTORITE = "fr.terminagotchi.maj"
        val URI: Uri = Uri.parse("content://$AUTORITE/terminagotchi.apk")
    }

    private fun fichier(uri: Uri): File {
        val ctx = context ?: throw FileNotFoundException()
        if (uri.authority != AUTORITE || uri.pathSegments != listOf("terminagotchi.apk")) throw FileNotFoundException()
        return Maj.fichier(ctx).takeIf { it.isFile } ?: throw FileNotFoundException()
    }

    override fun onCreate(): Boolean = true

    override fun getType(uri: Uri): String = Maj.MIME

    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        if (mode != "r") throw SecurityException("lecture seule")
        return ParcelFileDescriptor.open(fichier(uri), ParcelFileDescriptor.MODE_READ_ONLY)
    }

    override fun query(uri: Uri, projection: Array<String>?, selection: String?, selectionArgs: Array<String>?, sortOrder: String?): Cursor {
        val f = fichier(uri)
        val colonnes = projection ?: arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE)
        val c = MatrixCursor(colonnes, 1)
        c.addRow(colonnes.map { when (it) { OpenableColumns.DISPLAY_NAME -> f.name; OpenableColumns.SIZE -> f.length(); else -> null } })
        return c
    }

    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<String>?): Int = 0
    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<String>?): Int = 0
}

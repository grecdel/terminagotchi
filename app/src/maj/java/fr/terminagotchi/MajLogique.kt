package fr.terminagotchi

import org.json.JSONArray
import org.json.JSONObject
import java.math.BigInteger
import java.security.MessageDigest

/**
 * La mise à jour depuis l'appli : la logique pure (aucun réseau, aucun écran), la même que pc/tg/maj.py et
 * pc/tg/maj_signature.py. Vecteurs communs : donnees/maj/vecteurs.json (tests/jvm/Maj.kt, pc/outils/test_maj.py).
 *
 *  - une version est « 0.1.123 » (des nombres séparés par des points) ; on n'accepte qu'une version STRICTEMENT plus
 *    récente (jamais de retour en arrière, même signé) ;
 *  - le manifeste maj.json donne la version et, pour chaque fichier, son nom, sa taille, son empreinte SHA-256 ;
 *  - sa signature Ed25519 (RFC 8032) est vérifiée avec la clé PUBLIQUE embarquée (MajCle.kt). Android ne connaît
 *    Ed25519 qu'à partir de la version 13 : la vérification est donc écrite ici, avec BigInteger, sans bibliothèque.
 */
object MajLogique {
    const val PROJET = "terminagotchi"
    const val MAX_MANIFESTE = 64 * 1024
    const val MAX_FICHIER = 400L * 1024 * 1024
    val NOMS = mapOf("pyz" to "terminagotchi.pyz", "windows" to "terminagotchi-installeur.exe", "android" to "terminagotchi.apk")
    private val VERSION_RE = Regex("^[0-9]{1,6}(\\.[0-9]{1,9}){1,3}$")
    private val NOM_RE = Regex("^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
    private val SHA_RE = Regex("^[0-9a-f]{64}$")

    // ---------------------------------------------------------------- versions
    fun versionTuple(v: String?): List<Long>? = if (v == null || !VERSION_RE.matches(v)) null else v.split(".").map { it.toLong() }

    /** a est-elle STRICTEMENT plus récente que b ? (faux au moindre doute) */
    fun plusRecente(a: String?, b: String?): Boolean {
        val ta = versionTuple(a) ?: return false
        val tb = versionTuple(b) ?: return false
        for (i in 0 until maxOf(ta.size, tb.size)) {
            val x = ta.getOrElse(i) { 0L }
            val y = tb.getOrElse(i) { 0L }
            if (x != y) return x > y
        }
        return false
    }

    // ---------------------------------------------------------------- manifeste
    class Fichier(val nom: String, val taille: Long, val sha256: String)
    class Manifeste(val version: String, val fichiers: Map<String, Fichier>)

    fun lireManifeste(octets: ByteArray): Manifeste? = try {
        if (octets.size > MAX_MANIFESTE) null else {
            val m = JSONObject(String(octets, Charsets.UTF_8))
            val version = m.opt("version") as? String
            val liste = m.opt("fichiers") as? JSONArray
            if (m.opt("format") != 1 || m.opt("projet") != PROJET || m.opt("canal") != "stable" ||
                versionTuple(version) == null || liste == null) null else {
                val fichiers = LinkedHashMap<String, Fichier>()
                var bon = true
                for (i in 0 until liste.length()) {
                    val f = liste.opt(i) as? JSONObject
                    val nom = f?.opt("nom") as? String
                    val taille = when (val x = f?.opt("taille")) { is Int -> x.toLong(); is Long -> x; else -> -1L }
                    val sha = f?.opt("sha256") as? String
                    if (nom == null || sha == null || !NOM_RE.matches(nom) || taille <= 0 || taille > MAX_FICHIER ||
                        !SHA_RE.matches(sha) || nom in fichiers) { bon = false; break }
                    fichiers[nom] = Fichier(nom, taille, sha)
                }
                if (bon) Manifeste(version!!, fichiers) else null
            }
        }
    } catch (e: Exception) { null }

    /**
     * Que faire d'un manifeste reçu ?
     *  « illisible » : manifeste mal fait, ou version de l'appli inconnue ;
     *  « refusee »   : une clé est embarquée et la signature présentée est FAUSSE : rien n'est dit, rien n'est installé ;
     *  « a_jour »    : la version publiée n'est pas strictement plus récente ;
     *  « lien »      : plus récente mais pas vérifiable (pas de clé embarquée, pas de signature publiée, pas de fichier
     *                  pour cette forme) : on montre seulement l'adresse de la page ;
     *  « verifiee »  : plus récente ET signature bonne : le fichier peut être téléchargé puis installé.
     */
    class Resultat(val etat: String, val version: String? = null, val fichier: Fichier? = null)

    fun decider(courante: String?, manifeste: ByteArray?, signature: String?, cle: String?, forme: String): Resultat {
        if (versionTuple(courante) == null || manifeste == null) return Resultat("illisible")
        var signe = false
        if (!cle.isNullOrEmpty() && !signature.isNullOrEmpty()) {
            if (!verifierB64(cle, manifeste, signature)) return Resultat("refusee")
            signe = true
        }
        val m = lireManifeste(manifeste) ?: return Resultat("illisible")
        if (!plusRecente(m.version, courante)) return Resultat("a_jour", m.version)
        val f = m.fichiers[NOMS[forme]]
        return if (signe && f != null) Resultat("verifiee", m.version, f) else Resultat("lien", m.version)
    }

    // ---------------------------------------------------------------- Ed25519 (vérifier seulement)
    private val P: BigInteger = BigInteger.ONE.shiftLeft(255).subtract(BigInteger.valueOf(19))
    private val L: BigInteger = BigInteger.ONE.shiftLeft(252).add(BigInteger("27742317777372353535851937790883648493"))
    private val DEUX = BigInteger.valueOf(2)
    private val D: BigInteger = BigInteger.valueOf(-121665).multiply(BigInteger.valueOf(121666).modInverse(P)).mod(P)
    private val RACINE_M1: BigInteger = DEUX.modPow(P.subtract(BigInteger.ONE).shiftRight(2), P)

    /** un point en coordonnées étendues (X, Y, Z, T) */
    private class Pt(val x: BigInteger, val y: BigInteger, val z: BigInteger, val t: BigInteger)

    private val NEUTRE = Pt(BigInteger.ZERO, BigInteger.ONE, BigInteger.ONE, BigInteger.ZERO)
    private val BASE: Pt by lazy {
        val y = BigInteger.valueOf(4).multiply(BigInteger.valueOf(5).modInverse(P)).mod(P)
        val x = abscisse(y, false)!!
        Pt(x, y, BigInteger.ONE, x.multiply(y).mod(P))
    }

    private fun abscisse(y: BigInteger, signe: Boolean): BigInteger? {
        if (y >= P) return null
        val y2 = y.multiply(y)
        val x2 = y2.subtract(BigInteger.ONE).multiply(D.multiply(y2).add(BigInteger.ONE).modInverse(P)).mod(P)
        if (x2.signum() == 0) return if (signe) null else BigInteger.ZERO
        var x = x2.modPow(P.add(BigInteger.valueOf(3)).shiftRight(3), P)
        if (x.multiply(x).subtract(x2).mod(P).signum() != 0) x = x.multiply(RACINE_M1).mod(P)
        if (x.multiply(x).subtract(x2).mod(P).signum() != 0) return null
        if (x.testBit(0) != signe) x = P.subtract(x)
        return x
    }

    private fun additionner(a: Pt, b: Pt): Pt {
        val aa = a.y.subtract(a.x).multiply(b.y.subtract(b.x)).mod(P)
        val bb = a.y.add(a.x).multiply(b.y.add(b.x)).mod(P)
        val c = DEUX.multiply(a.t).multiply(b.t).multiply(D).mod(P)
        val d = DEUX.multiply(a.z).multiply(b.z).mod(P)
        val e = bb.subtract(aa)
        val f = d.subtract(c)
        val g = d.add(c)
        val h = bb.add(aa)
        return Pt(e.multiply(f).mod(P), g.multiply(h).mod(P), f.multiply(g).mod(P), e.multiply(h).mod(P))
    }

    private fun multiplier(n: BigInteger, point: Pt): Pt {
        var q = NEUTRE
        var pt = point
        for (i in 0 until n.bitLength()) {
            if (n.testBit(i)) q = additionner(q, pt)
            pt = additionner(pt, pt)
        }
        return q
    }

    private fun egaux(a: Pt, b: Pt): Boolean =
        a.x.multiply(b.z).subtract(b.x.multiply(a.z)).mod(P).signum() == 0 &&
            a.y.multiply(b.z).subtract(b.y.multiply(a.z)).mod(P).signum() == 0

    /** octets « petit-boutistes » → nombre positif */
    private fun nombre(o: ByteArray): BigInteger = BigInteger(1, o.reversedArray())

    private fun decoder(o: ByteArray): Pt? {
        if (o.size != 32) return null
        val brut = nombre(o)
        val signe = brut.testBit(255)
        val y = brut.clearBit(255)
        val x = abscisse(y, signe) ?: return null
        return Pt(x, y, BigInteger.ONE, x.multiply(y).mod(P))
    }

    /** Vrai seulement si `signature` (64 octets) est bien celle de `message` pour la clé publique `cle` (32 octets). */
    fun verifier(cle: ByteArray, message: ByteArray, signature: ByteArray): Boolean = try {
        if (cle.size != 32 || signature.size != 64) false else {
            val a = decoder(cle)
            val r = decoder(signature.copyOfRange(0, 32))
            val s = nombre(signature.copyOfRange(32, 64))
            if (a == null || r == null || s >= L) false else {
                val md = MessageDigest.getInstance("SHA-512")
                md.update(signature, 0, 32)
                md.update(cle)
                md.update(message)
                val h = nombre(md.digest()).mod(L)
                egaux(multiplier(s, BASE), additionner(r, multiplier(h, a)))
            }
        }
    } catch (e: Exception) { false }

    /** du base64 strict → exactement `taille` octets, sinon null */
    fun deBase64(texte: String?, taille: Int): ByteArray? = try {
        java.util.Base64.getDecoder().decode((texte ?: "").trim()).takeIf { it.size == taille }
    } catch (e: Exception) { null }

    fun verifierB64(cle: String?, message: ByteArray, signature: String?): Boolean {
        val c = deBase64(cle, 32) ?: return false
        val s = deBase64(signature, 64) ?: return false
        return verifier(c, message, s)
    }

    fun sha256(o: ByteArray): String = MessageDigest.getInstance("SHA-256").digest(o).joinToString("") { "%02x".format(it) }
}

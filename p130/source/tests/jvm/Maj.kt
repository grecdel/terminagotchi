/*
 * Test JVM de la mise à jour depuis l'appli : app/src/maj/java/fr/terminagotchi/MajLogique.kt (la logique pure, sans
 * réseau ni écran), avec les MÊMES vecteurs que le PC (donnees/maj/vecteurs.json, écrits par pc/outils/vecteurs_maj.py
 * et rejoués par pc/outils/test_maj.py) :
 *   1. comparaison de versions (0.1.10 > 0.1.9, même version = non, version mal écrite = non) ;
 *   2. Ed25519 : les vecteurs de la RFC 8032 acceptés ; message, signature, clé changés : refusés ;
 *   3. les décisions : signé et plus récent = « verifiee » ; manifeste falsifié, signature d'une autre clé = « refusee » ;
 *      version plus ancienne ou égale = « a_jour » (jamais de retour en arrière) ; clé vide ou pas de signature = « lien »
 *      seulement (jamais d'installation) ; manifestes mal faits = « illisible ».
 *
 *   kotlinc -cp <org.json> app/src/maj/java/fr/terminagotchi/MajLogique.kt tests/jvm/Maj.kt -d maj.jar
 *   java -cp <org.json>:maj.jar:kotlin-stdlib.jar MajKt donnees/maj/vecteurs.json
 * (MajLogique.kt n'utilise qu'org.json et java.* : pas besoin des imitations d'android.*)
 */
import fr.terminagotchi.MajLogique
import org.json.JSONObject
import java.io.File

var okM = 0
var koM = 0

fun verifM(c: Boolean, m: String) {
    if (c) okM++ else koM++
    println((if (c) "  ✔ " else "  ✖ ") + m)
}

fun hex(s: String): ByteArray = ByteArray(s.length / 2) { s.substring(2 * it, 2 * it + 2).toInt(16).toByte() }

fun texteOuNull(o: JSONObject, k: String): String? = if (o.isNull(k)) null else o.getString(k)

fun main(args: Array<String>) {
    val v = JSONObject(File(args.getOrElse(0) { "donnees/maj/vecteurs.json" }).readText(Charsets.UTF_8))

    println("1. Versions")
    val versions = v.getJSONArray("versions")
    val fausses = mutableListOf<String>()
    for (i in 0 until versions.length()) {
        val x = versions.getJSONObject(i)
        if (MajLogique.plusRecente(x.getString("a"), x.getString("b")) != x.getBoolean("plus_recente")) fausses.add(x.getString("a") + " / " + x.getString("b"))
    }
    verifM(fausses.isEmpty() && versions.length() >= 20, "${versions.length()} comparaisons, comme en Python ${fausses.take(2)}")
    verifM(MajLogique.plusRecente("0.1.10", "0.1.9") && !MajLogique.plusRecente("0.1.9", "0.1.9") && !MajLogique.plusRecente("0.1.8", "0.1.9"),
        "0.1.10 > 0.1.9 ; même version : non ; plus ancienne : non")

    println("2. Ed25519 (RFC 8032)")
    val rfc = v.getJSONArray("rfc8032")
    var tous = rfc.length() == 3
    for (i in 0 until rfc.length()) {
        val x = rfc.getJSONObject(i)
        tous = tous && MajLogique.verifier(hex(x.getString("cle")), hex(x.getString("message")), hex(x.getString("signature")))
    }
    verifM(tous, "les 3 vecteurs de la RFC 8032 sont acceptés")
    val x = rfc.getJSONObject(2)
    val cle = hex(x.getString("cle")); val msg = hex(x.getString("message")); val sig = hex(x.getString("signature"))
    val sig2 = sig.copyOf().also { it[63] = (it[63].toInt() xor 1).toByte() }
    verifM(!MajLogique.verifier(cle, msg + byteArrayOf(1), sig) && !MajLogique.verifier(cle, msg, sig2) &&
        !MajLogique.verifier(cle, msg, sig.copyOf(10)) && !MajLogique.verifier(cle.copyOf(31), msg, sig) &&
        !MajLogique.verifier(ByteArray(32), msg, sig) && !MajLogique.verifier(ByteArray(32) { -1 }, msg, sig),
        "message changé, signature changée, tailles fausses, clés impossibles : refusés")
    verifM(!MajLogique.verifierB64("", msg, "") && !MajLogique.verifierB64(null, msg, null) && !MajLogique.verifierB64("@@@", msg, "###"),
        "en base64 : vide ou illisible = refusé, jamais d'erreur")

    println("3. Décisions (mêmes vecteurs que le PC)")
    val dec = v.getJSONArray("decisions")
    val faux = mutableListOf<String>()
    val parEtat = mutableMapOf<String, MutableList<JSONObject>>()
    for (i in 0 until dec.length()) {
        val c = dec.getJSONObject(i)
        val a = c.getJSONObject("attendu")
        val r = MajLogique.decider(texteOuNull(c, "courante"), c.getString("manifeste").toByteArray(Charsets.UTF_8),
            texteOuNull(c, "signature"), texteOuNull(c, "cle"), c.getString("forme"))
        if (r.etat != a.getString("etat") || r.version != texteOuNull(a, "version") || r.fichier?.nom != texteOuNull(a, "fichier")) {
            faux.add(c.getString("nom") + " → " + r.etat)
        }
        parEtat.getOrPut(a.getString("etat")) { mutableListOf() }.add(c)
    }
    verifM(faux.isEmpty(), "${dec.length()} décisions, comme en Python ${faux.take(2)}")
    verifM((parEtat["verifiee"] ?: emptyList()).size == 3 && parEtat["verifiee"]!!.all { !it.isNull("signature") && it.getString("cle").isNotEmpty() },
        "« on peut installer » seulement avec une clé embarquée ET une bonne signature")
    var jamais = true
    for (i in 0 until dec.length()) {
        val c = dec.getJSONObject(i)
        if (c.getString("cle").isEmpty()) {
            val r = MajLogique.decider(texteOuNull(c, "courante"), c.getString("manifeste").toByteArray(Charsets.UTF_8),
                texteOuNull(c, "signature"), "", c.getString("forme"))
            jamais = jamais && r.etat != "verifiee" && r.fichier == null
        }
    }
    verifM(jamais, "clé publique vide : jamais d'installation (au mieux le lien)")
    verifM((parEtat["refusee"] ?: emptyList()).count { "falsifié" in it.getString("nom") } >= 2 &&
        (parEtat["refusee"] ?: emptyList()).any { "AUTRE clé" in it.getString("nom") }, "manifeste falsifié et signature d'une autre clé : refusés")
    verifM((parEtat["a_jour"] ?: emptyList()).count { "retour en arrière" in it.getString("nom") } == 2,
        "une version plus ancienne, même bien signée, n'est jamais proposée")
    verifM(MajLogique.sha256(ByteArray(0)) == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855", "empreinte SHA-256 en minuscules")

    println("\n$okM ✔  $koM ✖")
    if (koM > 0) System.exit(1)
}

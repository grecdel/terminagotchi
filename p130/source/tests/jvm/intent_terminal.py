"""Exécuter depuis la racine avec Python 3, Kotlin 1.9.24 et Java.
Les méthodes réelles de l'activité et de la bulle sont compilées ensemble.
Les doublures remplacent le framework, la saisie et la validation, jamais de shell.
"""
from pathlib import Path
import subprocess
import tempfile

src = Path("app/src/main/java/fr/terminagotchi")
activity = (src / "TerminalActivity.kt").read_text()
service = (src / "BulleService.kt").read_text()

def method(source, name):
    start = source.index("    private fun " + name + "(")
    return source[start:source.index("\n    }", start) + 6]

# Couper juste avant le premier accès aux données de scénario. Le compteur
# remplace toutes les mutations de la partie et les écritures de sauvegarde.
essais = method(activity, "essais")
garde = essais[:essais.index('        i.getStringExtra("essai_dressage")')]
code = """
package fr.terminagotchi
import android.content.Intent
class TerminalActivity {
    private val menu = object { val ouvert = false }
    private val jeu = object { val existe = true }
    private val saisie = object {
        val text get() = ligne
        fun setText(s: String) { ligne = s }
    }
    var ligne = ""
    var validations = 0
    private val enCours = false
    private fun remplacerSaisie(s: String) { ligne = s }
    private fun valider() { validations++ }
    private val applicationInfo = android.content.pm.ApplicationInfo()
    var accesScenario = 0
    fun scenario(i: Intent, flags: Int) {
        applicationInfo.flags = flags
        essais(i)
    }
    fun recevoir(i: Intent?) = commandeExterne(i)
""" + garde + """
        accesScenario++
    }
""" + method(activity, "commandeExterne") + """
}
class BulleService {
    lateinit var dernier: Intent
    private fun fermerMenu() {}
    private fun startActivity(i: Intent) { dernier = i }
    fun proposer(s: String) = ouvrirJeu(s)
""" + method(service, "ouvrirJeu") + """
}
fun main() {
    val terminal = TerminalActivity()
    val bulle = BulleService()
    val externe = Intent(bulle, TerminalActivity::class.java)
    externe.putExtra("tg_commande", "exemple fictif")
    terminal.recevoir(externe)
    check(terminal.validations == 0 && terminal.ligne.isEmpty()) { "texte externe accepté" }
    bulle.proposer("carte")
    val ticket = bulle.dernier.extras.values.single()
    check(ticket != "carte")
    externe.putExtra(bulle.dernier.extras.keys.single(), "inconnu")
    terminal.recevoir(externe)
    check(terminal.ligne.isEmpty())
    val copie = Intent(bulle, TerminalActivity::class.java)
    copie.extras.putAll(bulle.dernier.extras)
    terminal.recevoir(bulle.dernier)
    check(terminal.ligne == "carte" && terminal.validations == 0)
    terminal.ligne = ""
    terminal.recevoir(copie)
    check(terminal.ligne.isEmpty())
    bulle.proposer("ancien")
    val ancien = bulle.dernier
    bulle.proposer("récent")
    terminal.recevoir(ancien)
    check(terminal.ligne.isEmpty())
    terminal.ligne = "brouillon"
    terminal.recevoir(bulle.dernier)
    check(terminal.ligne == "brouillon")
    terminal.ligne = ""
    bulle.proposer("langue")
    android.os.SystemClock.temps += 60_000
    terminal.recevoir(bulle.dernier)
    check(terminal.ligne.isEmpty() && terminal.validations == 0)
    externe.putExtra("essai_dressage", "fictif")
    terminal.scenario(externe, 0)
    terminal.scenario(externe, 4)
    check(terminal.accesScenario == 0)
    terminal.scenario(externe, android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)
    check(terminal.accesScenario == 1)
    println("OK : scénarios refusés en release et admis en debug")
    println("OK : texte externe, faux ticket, bulle locale, rejeu, remplacement, brouillon, expiration")
}
"""

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / "Test.kt").write_text(code)
    (folder / "Intent.kt").write_text("""
package android.content
class Intent(ctx: Any, cible: Class<*>) {
    companion object { const val FLAG_ACTIVITY_NEW_TASK = 1; const val FLAG_ACTIVITY_SINGLE_TOP = 2 }
    val extras = mutableMapOf<String, String>()
    fun addFlags(n: Int) = this
    fun putExtra(k: String, v: String) { extras[k] = v }
    fun getStringExtra(k: String) = extras[k]
    fun removeExtra(k: String) { extras.remove(k) }
}
""")
    (folder / "Info.kt").write_text("""
package android.content.pm
class ApplicationInfo {
    companion object { const val FLAG_DEBUGGABLE = 2 }
    var flags = 0
}
""")
    (folder / "Clock.kt").write_text("""
package android.os
object SystemClock { var temps = 0L; fun elapsedRealtime() = temps }
""")
    files = [*folder.glob("*.kt"), *src.glob("BrouillonBulle.kt")]
    subprocess.run(["kotlinc", *files, "-nowarn", "-d", folder / "test.jar"], check=True)
    subprocess.run(["kotlin", "-cp", folder / "test.jar", "fr.terminagotchi.TestKt"], check=True)

if activity.count("commandeExterne(intent)") != 2 or activity.count("essais(intent)") != 2:
    raise AssertionError("Vérifier la couverture du lancement et de la reprise")

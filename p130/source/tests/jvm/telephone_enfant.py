"""JVM, sans Android ni réseau. Garde et aiguillage réels, profils synthétiques.
Les autres simulateurs et le catalogue général sont remplacés par des compteurs.
"""
from pathlib import Path
import re
import subprocess
import tempfile

src = Path("app/src/main/java/fr/terminagotchi")
source = (src / "Commandes.kt").read_text()
documents = (src / "DocumentsJeu.kt").read_text()

def methode(texte, signature):
    debut = texte.index("    " + signature)
    return texte[debut:texte.index("\n    }", debut) + 6]

executer = methode(source, "fun executer(")
sync = methode(source, "fun sync(")
compagnon = source[source.index("    companion object {"):]
catalogue = methode(source, "private fun catalogue(")
# L'ancien aiguillage Android ne doit pas subsister derrière les modèles exacts.
if re.search(r'"(?:applis|ouvre|web|appelle|sms|partage|lampe|vibre|batterie|dis|reglages)"\s*->'
             r'|\b(?:Intent|(?<![.])lancer|startActivity|requestPermissions)\s*\(', catalogue):
    raise RuntimeError("Branche téléphone native dans le catalogue")
if '"carte" ->' not in catalogue or "Maison.carte(" not in catalogue:
    raise RuntimeError("Carte locale absente")
aiguillage = catalogue[:catalogue.index("        val mots =")] + """
        lectures.add(ligne)
        return Reponse("lu")
    }
"""
# Réutiliser le véritable routage des documents jusqu'à la branche Tour.
garde = methode(documents, "fun repondre(")
garde = garde[:garde.index("        val c = Histoire.leconCourante(j)")] + """
        error("Le modèle doit être traité par TourSimulee")
    }
"""
tour = (src / "TourSimulee.kt").read_text()
if re.search(r"android[.]|java[.]net|ProcessBuilder|Runtime[.]|[.]exec\s*\(|startActivity|requestPermissions|openConnection", tour):
    raise RuntimeError("API externe dans TourSimulee")

code = """
package fr.terminagotchi
import java.io.File
class Jeu {
    val terrain = File("terrain")
    var niveau = 1
    var etape = 0
    val effets = mutableMapOf<String, Any>()
    fun module(nom: String) = effets.also { check(nom == "tourSimulee") }
}
class Etape(val cmd:String)
class Chap(val id:String, val piece:String, val lecons:List<String>)
class Lecon(val id:String, val chap:Chap, val etapes:List<Etape>,val niveau:Int=1)
object Langue { const val courante = "fr" }
object Histoire {
    var active: Lecon? = null
    fun leconCourante(j:Jeu) = active
    fun faits(j:Jeu) = emptyList<String>()
    fun etapes(j:Jeu,id:String) = emptyList<Etape>()
}
object DocumentsJeu {
""" + garde + """
}
object Recettes {
    fun repondre(j:Jeu, f:File, s:String):Nothing = error("Recette inattendue")
}
object PosteSimule {
    fun repondre(j:Jeu, f:File, s:String):Nothing = error("Poste inattendu")
}
object Port {
    fun simuler(j:Jeu, f:File, s:String):Nothing = error("Port inattendu")
}
class Commandes {
    class Reponse(val texte: String, val couleur: Int? = null, val sansTour: Boolean = false)
    val jeu = Jeu()
    var ici = File("ailleurs")
    fun dossier() = ici
    val lectures = mutableListOf<String>()
    private fun t(cle: String, vararg args: Pair<String, String>) = cle
""" + executer + "\n" + sync + "\n" + aiguillage + "\n" + compagnon + """
object Shell {
    fun exercice(ligne: String) = ligne == "pwd"
}
fun main() {
    val service = Commandes()
    for (forcer in listOf(true, false)) for (silence in listOf(true, false)) {
        val texte = service.sync(forcer, silence).texte
        check(if (silence) texte.isEmpty() else texte.startsWith("🔒"))
    }
    val simulations = listOf("ping -c 3 example.com", "web example.com", "lampe on", "lampe off",
        "vibre 300", "batterie", "applis", "ouvre parametres", "web wikipedia.org", "carte tour eiffel",
        "dis bonjour", "partage coucou", "sms Pixou coucou")
    fun verrou(ligne:String) {
        val avant = service.jeu.effets.toMap()
        val r = checkNotNull(service.executer(ligne)) { "Renvoi au shell pour « $ligne »" }
        check(r.sansTour && r.texte.startsWith("🔒") && service.jeu.effets == avant &&
            service.lectures.isEmpty()) { "Action hors leçon pour « $ligne »" }
    }
    for (ligne in simulations) {
        check(Commandes.locale(ligne) && Commandes.modeleDocument(ligne))
        check(Commandes.modeleTour(ligne) && !Commandes.modelePort(ligne) &&
            !Commandes.modelePoste(ligne.lowercase()) && !Commandes.modeleRecette(ligne))
        Histoire.active = null
        verrou(ligne)
        val zone = if (ligne in simulations.take(2)) "tour" else "telephone"
        val chapitre = Chap(zone,zone,listOf(zone+"0"))
        val etapes = listOf(Etape(ligne), Etape("suite"))
        service.ici = File(service.jeu.terrain, zone)
        Histoire.active = Lecon("autre",Chap("robots",zone,listOf("autre")),etapes)
        verrou(ligne)
        Histoire.active = Lecon(zone+"0",chapitre,etapes)
        service.jeu.niveau = 0
        verrou(ligne)
        service.jeu.niveau = 1
        service.ici = File("ailleurs")
        verrou(ligne)
        service.ici = File(service.jeu.terrain, zone)
        Histoire.active = Lecon(zone+"0",chapitre,etapes.reversed())
        verrou(ligne)
        Histoire.active = Lecon(zone+"0",chapitre,etapes)
        val r = checkNotNull(service.executer(ligne))
        check(!r.sansTour && r.texte.startsWith("Simulation • Termina") && service.jeu.effets.size == 1)
        service.jeu.effets.clear()
        service.jeu.etape = 1
        val relue = checkNotNull(service.executer(ligne))
        check(relue.sansTour && "Relecture" in relue.texte && service.jeu.effets.isEmpty())
        service.jeu.etape = 0
    }
    Histoire.active = null
    check(service.lectures.isEmpty())
    val refus = listOf("sms exemple fictif", "appelle", "carte lieu", "carte\\tlieu", "carte\\nlieu",
        "ouvre", "web", "partage", "lampe", "vibre", "dis", "reglages", "batterie info", "applis liste",
        "appelle 000", "sms 000 coucou", "sms Pixou autre", "sms pixou coucou", "partage autre", "dis salut",
        "ouvre reglages", "carte Paris", "lampe auto", "vibre 301", "web https://example.com", "web exemple.invalid",
        "ping -c 4 example.com", "ping -c 3 exemple.invalid", "web  example.com", "lampe\\ton", "carte tour\\neiffel",
        "compte", "site", "sync", "drapeau", "notif", "notifs", "bulle", "edite", "doom",
        "atelier", "for", "serveur", "curl", "inconnue", "guide autre", "etat autre", "") +
        simulations.flatMap { listOf(it.uppercase(), "$it autre", "$it; pwd", "$it\\nls", "$it | sh") }
    for (ligne in refus) {
        val r = service.executer(ligne)
        check(!Commandes.locale(ligne) && r != null && r.texte.startsWith("🔒") &&
            service.lectures.isEmpty() && service.jeu.effets.isEmpty()) { "Filtre ouvert pour « $ligne »" }
    }
    check(service.executer("pwd") == null && service.lectures.isEmpty())
    val locales = listOf("carte", "etat", "envies", "envie", "album", "gouts", "goûts",
        "arbre", "aile", "ailes", "histoire", "guide", "types", "quetes", "quete", "journal", "sac", "plan")
    for (mot in locales) check(service.executer("  " + mot.uppercase() + "  ")?.texte == "lu")
    check(service.lectures == locales && service.jeu.effets.isEmpty())
    println("OK : ${refus.size} refus, ${simulations.size} simulations sans tour hors leçon, ${locales.size} lectures, un exercice, quatre synchronisations bloquées")
}
"""
with tempfile.TemporaryDirectory() as tmp:
    test = Path(tmp) / "Test.kt"
    jar = Path(tmp) / "test.jar"
    test.write_text(code)
    subprocess.run(["kotlinc", test, src / "TourSimulee.kt", "-nowarn", "-d", jar], check=True)
    subprocess.run(["kotlin", "-cp", jar, "fr.terminagotchi.TestKt"], cwd=tmp, check=True)

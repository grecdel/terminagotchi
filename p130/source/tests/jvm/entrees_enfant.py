"""Contrat de câblage et garde réelle de la saisie. Pas d'Android dans ce banc."""
from pathlib import Path
import re
import subprocess
import tempfile

src = Path("app/src/main/java/fr/terminagotchi")
def lire(nom):
    return (src / (nom + ".kt")).read_text()

def verifier(ok, raison):
    if not ok:
        raise RuntimeError(raison)

activite = lire("TerminalActivity")
hors_tour = activite.split("if (interne.sansTour) {", 1)[1].split("return", 1)[0]
verifier(hors_tour.strip().startswith("if (interne.sauverSansTour) jeu.sauver()")
         and hors_tour.count("jeu.sauver()") == 1, "reprise après correction hors tour")
verifier(not re.search(r"android[.]|java[.](net|io)|ProcessBuilder|Runtime[.]|[.]exec\s*\(|startActivity|requestPermissions|openConnection|\bFile\s*\(|[.]sauver\(", lire("VagueSimulee")),
         "API externe ou sauvegarde directe dans la vague")
print("OK statique : grande vague isolée et sauvegarde conditionnelle hors tour", flush=True)
for ligne in activite.splitlines():
    if "android.util.Log.e(" in ligne:
        appel = ligne.split("android.util.Log.e(",1)[1].split(")",1)[0]
        verifier("$" not in appel and ", e" not in appel, "Journal de panne avec données dynamiques")
for nom in ("garderLesPannes", "panneDeLaDerniereFois", "panneDuJeu"):
    bloc = activite.split("private fun "+nom+"(",1)[1].split("{",1)[1].strip()
    verifier(bloc.startswith("if (Shell.educatif) return"), "Journal de panne "+nom)
commandes = lire("Commandes")
widget = lire("WidgetCreature")
for classe, methodes in (("NotifVie",("onReceive","maj")),("Rappels",("onReceive","programmer","notifier"))):
    for nom in methodes:
        corps=lire(classe).split("fun "+nom+"(",1)[1].split("{",1)[1].strip()
        verifier(corps.startswith("if (Shell.educatif) return"), classe+"."+nom)
print("OK statique : rappels et notifications inactifs, y compris depuis le widget")
for p in src.glob("*.kt"):
    verifier(not re.search(r"\bProcessBuilder\s*\(|\bRuntime\s*\.\s*getRuntime\s*\(\s*\)\s*\.\s*exec\s*\(", p.read_text()), p.name)
# Aucune demande de permission sans le verrou éducatif.
for appel in re.finditer(r"\brequestPermissions\s*\(", activite):
    debut = activite[:appel.start()].rstrip().rsplit("if (", 1)[-1]
    verifier(debut.startswith("!Shell.educatif &&") and debut.endswith("{") and "||" not in debut, "permission Android")
for nom in ("sauvegarde", "demanderBug", "ouvrirPageBug", "demanderFichierBug"):
    corps = activite.split("private fun "+nom+"(",1)[1].split("{",1)[1].strip()
    verifier(corps.startswith("if (Shell.educatif) return"), "action externe "+nom)
verifier('if (Shell.educatif && a in setOf("carte:enregistrer", "carte:partager")) return' in activite,
         "export ou partage de carte")

verifier('Intent(ctx, TerminalActivity::class.java)' in widget and
         'PendingIntent.FLAG_IMMUTABLE' in widget and "putExtra" not in widget, "widget")
verifier(activite.index("if (!autorisee(l))") < activite.index("o.mettreDeCote(l"), "file")
valider = activite.split("private fun valider(",1)[1]
verifier(valider.index("!autorisee(ligne)") < valider.index("jeu.historique.add(ligne)") <
         valider.index("commandes.executer(ligne)") < valider.index("shell.executer(ligne)"), "ordre")
pause = valider.split("val interne = commandes.executer(ligne)",1)[1].split("if (interne.sansTour)",1)[1]
verifier("return" in pause.split("}",1)[0] and pause.index("return") < pause.index("apresCommande("), "tour malgré refus")
verifier("valider(a)" in activite and "shell.elements(chemin)" in activite, "reprise et Tab")
for f, motif, sorties in [
    ("Port", "if (Shell.educatif) return", ["Socket().use", "ServerSocket()"]),
    ("Classe", "if (Shell.educatif)", ["java.net.Socket()", "java.net.DatagramSocket("]),
    ("Recensement", "if (Shell.educatif) return", ["URL(url).openConnection", "URL(INFO).openConnection"]),
    ("MenuParties", "if (Shell.educatif) return", [".openConnection()"]),
    ("BulleService", "if (Shell.educatif) return", ["act.startActivity(Intent(Settings."])
]:
    for effet in sorties:
        prefixe = lire(f).split(effet,1)
        verifier(len(prefixe)==2 and motif in prefixe[0].rsplit("fun ",1)[-1], f+" "+effet)
print("OK statique : file, Tab, widget immuable, absence de lancement natif, gardes réseau et overlay", flush=True)

def methode(texte, nom):
    i = texte.index("    private fun "+nom+"(")
    return texte[i:texte.index("\n    }", i)+6]

garde = methode(activite,"autorisee")
catalogue = commandes[commandes.index("    companion object {"):]
test = """
package fr.terminagotchi
object Regles { fun premierMot(s:String) = s.substringBefore(' ') }
object Langue { const val courante="fr" }
fun t(k:String, vararg p:Pair<String,Any?>) = k
class Commandes {
""" + catalogue + """
class Entree {
""" + garde + """
    fun accepte(s:String) = autorisee(s)
}
fun main() {
    check(Shell.educatif)
    val entree = Entree()
    val oui = listOf("pwd","ls","echo Pixou","whoami","cd ~/terrain_terminagotchi","mkdir nid",
        "carte","aide","langue en","clavier on","classe","terminal","exit")
    val fictives = listOf("ping -c 3 example.com", "web example.com", "lampe on", "lampe off",
        "vibre 300", "batterie", "applis", "ouvre parametres", "web wikipedia.org", "carte tour eiffel",
        "dis bonjour", "partage coucou", "sms Pixou coucou")
    val non = listOf("web exemple.invalid","partage message","sms fictif","appelle 000","carte lieu",
        "lampe","vibre","sauvegarde exporter","backup import","tg bug","bug","maj","site","sync","compte",
        "classe place 0000","ssh","curl","edite","sh","atelier","cat ../../autre","cd ../autre","ls | sh",
        "echo test; ls","tg terminal autre","pwd\\nls")
    val variantes = listOf("sms Pixou autre","sms 000 coucou","sms pixou coucou","appelle Pixou",
        "partage autre","dis salut","applis filtre","batterie info","ouvre reglages","reglages",
        "web https://example.com","web wikipedia.com","carte paris","lampe auto","vibre 301",
        "ping -c 4 example.com","ping -c 3 exemple.invalid","sh -c id","chmod 777 test","su",
        "tg signaler","notif on","notifs on","bulle on","parent temps 50","debloquer tout") +
        fictives.flatMap { listOf(it.uppercase(), "$it autre", "$it; pwd", "$it\\nls", "$it | sh") }
    for (s in fictives) {
        check(entree.accepte(s) && Commandes.modeleTour(s) && Commandes.modeleDocument(s) &&
            Commandes.locale(s) && !Shell.exercice(s)) { "Collision de routage : $s" }
    }
    for (s in variantes) check(!entree.accepte(s) && !Commandes.locale(s) && !Shell.exercice(s)) { s }
    for (s in oui) check(entree.accepte(s)) { s }
    for (s in non) check(!entree.accepte(s)) { s }
    println("OK garde de saisie avec Shell et Commandes.locale réels : " + oui.size + " permis, " + fictives.size + " fictifs, " + (non.size + variantes.size) + " refusés")
}
"""
with tempfile.TemporaryDirectory() as d:
    dossier = Path(d)
    (dossier / "Test.kt").write_text(test)
    jar = dossier / "test.jar"
    subprocess.run(["kotlinc", dossier / "Test.kt", src/"Shell.kt",src/"Racine.kt","-nowarn","-d",jar],check=True)
    subprocess.run(["kotlin","-cp",jar,"fr.terminagotchi.TestKt"],cwd=dossier,check=True)

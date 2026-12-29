"""Inventaire Android en français, sans interpréter les commandes.
Depuis la racine, mêmes --classes --android --stdlib --json --assets que
parcours_enfant.py, plus --sortie <préfixe> --revision <commit des classes>.
JDK 17 et kotlinc. Le profil et les classes de test sont temporaires.
"""
import argparse
import ast
from collections import Counter
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
for nom in ("classes", "android", "stdlib", "json", "assets", "sortie"):
    parser.add_argument("--" + nom, required=True, type=Path)
parser.add_argument("--revision", required=True)
parser.add_argument("--refus-crypte", nargs="+", type=Path, metavar="INVENTAIRE",
                    help="Reclasser sans exécution les anciens refus cr2 à cr14")
args = parser.parse_args()
if sha256(args.json.read_bytes()).hexdigest() != "3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed":
    raise ValueError("org.json:json:20240303 attendu")

# Réutiliser uniquement les doublures du banc de parcours, sans lancer son scénario.
banc = Path(__file__).with_name("parcours_enfant.py")
arbre = ast.parse(banc.read_text())
mocks, = [ast.literal_eval(n.value) for n in ast.walk(arbre) if isinstance(n, ast.Assign)
          and any(isinstance(k, ast.Name) and k.id == "mocks" for k in n.targets)]
reference = banc.with_name("SanteSauvegarde.kt").read_text()
appareil = reference[reference.index("class ActifsSS"):reference.index("var okSS")]

source = r"""
import fr.terminagotchi.*
import java.io.File
import org.json.JSONArray
import org.json.JSONObject

fun main(args: Array<String>) {
    val appels = java.util.concurrent.atomic.AtomicInteger()
    val garde = object : SecurityManager() {
        override fun checkPermission(p: java.security.Permission) {
            if (p is java.net.SocketPermission) interdit()
        }
        private fun interdit(): Nothing {
            appels.incrementAndGet()
            throw AssertionError("Effet externe")
        }
        override fun checkExec(cmd: String) { interdit() }
        override fun checkListen(port: Int) { interdit() }
        override fun checkConnect(host: String, port: Int) { interdit() }
    }
    System.setSecurityManager(garde)
    check(System.getSecurityManager() === garde)
    val app = AppareilSS(File(args[1],"profil").apply { check(mkdir()) }, File(args[0]))
    Langue.init(app)
    Langue.definir("fr")
    Parties.nouvelle(app)
    val jeu = Jeu(app)
    jeu.changerLangue("fr")
    val catalogue = jeu.catalogue
    val chapitres = Histoire.CHAPITRES
    val ids = chapitres.flatMap { it.lecons }
    check(ids.isNotEmpty() && ids.distinct().size == ids.size)
    check(catalogue.keys.containsAll(ids)) { "Leçons manquantes : ${ids - catalogue.keys}" }
    fun classe(cmd: String): String = when {
        Shell.exercice(cmd) -> "exercice"
        Commandes.locale(cmd) -> "locale"
        else -> "refusée"
    }
    check(classe("pwd") == "exercice" && classe("carte") == "locale")
    check(classe("carte lieu") == "refusée" && classe("commande_inconnue") == "refusée")
    if (args.size == 3) {
        val anciens = JSONArray(File(args[2]).readText())
        check(anciens.length() in setOf(21,39,50))
        for (i in 0 until anciens.length()) {
            check(classe(anciens.getString(i)) == "refusée") { "Ancien refus admis à l’indice $i" }
        }
        println("OK ${anciens.length()} anciens refus de la Crypte maintenus, classification seule")
    }
    fun entree(cmd: String): JSONObject {
        check(cmd.isNotBlank())
        return JSONObject().put("commande", cmd).put("classe", classe(cmd))
    }
    val lecons = JSONArray()
    for (id in ids + (catalogue.keys - ids.toSet())) {
        val l = catalogue.getValue(id)
        val etapes = JSONArray()
        for (e in l.etapes) {
            etapes.put(entree(e.cmd).put("expert",e.expert).put("echecAttendu",e.echoue)
                .put("reseauFacultatif",e.reseau).put("verificationFichier",e.fs != null)
                .put("depuis",e.depuis).put("lieu",e.ou).put("destination",e.ici))
        }
        lecons.put(JSONObject().put("id",id).put("titre",l.titre)
            .put("chapitre",Histoire.chapitreDeLecon(id)?.id ?: "hors-chapitres")
            .put("etapes",etapes))
    }
    val oeuf = JSONArray()
    for (ligne in Intro.liste()) oeuf.put(entree(Intro.commandeDe(ligne)).put("id",ligne.id))
    val prerequis = Port.manque(jeu)
    check(lecons.length() == catalogue.size && appels.get() == 0)
    File(args[1],"donnees.json").writeText(JSONObject().put("lecons",lecons).put("oeuf",oeuf)
        .put("portManque",JSONArray(prerequis)).put("chapitres",chapitres.size).put("tentativesExternes",appels.get()).toString())
}
"""
with tempfile.TemporaryDirectory() as dossier:
    tmp = Path(dossier)
    for classe, contenu in mocks.items():
        cible = tmp / (classe + ".java")
        cible.parent.mkdir(exist_ok=True, parents=True)
        cible.write_text("package " + classe.rsplit("/",1)[0].replace("/",".") + ";\n" + contenu)
    cp = os.pathsep.join(str(p.resolve()) for p in (tmp, args.classes, args.json, args.stdlib, args.android))
    subprocess.run(["javac", "-cp", cp, "-d", tmp, *tmp.rglob("*.java")], check=True)
    kt = tmp / "Inventaire.kt"
    kt.write_text(source + "\n" + appareil)
    subprocess.run(["kotlinc", "-Xskip-metadata-version-check", "-jvm-target", "17", "-cp", cp,
                    kt, "-nowarn", "-d", tmp / "tests.jar"], check=True)
    sources = []
    if args.refus_crypte:
        refus = []
        if len(args.refus_crypte) not in (2,3,4):
            parser.error("Fournir les inventaires P125 et P126, puis P127 et P128 pour cr7 à cr14")
        groupes = ({"cr2","cr3"}, {"cr4","cr5","cr6"}, {"cr7","cr8","cr9","cr10","cr11"}, {"cr12","cr13","cr14"})
        for fichier, ids, nombre in zip(args.refus_crypte, groupes, (9,12,18,11)):
            anciens = [e["commande"] for l in json.loads(fichier.read_text())["lecons"]
                       if l["id"] in ids for e in l["etapes"] if e["classe"] == "refusée"]
            if len(anciens) != nombre:
                raise ValueError("Inventaire historique incomplet")
            refus.extend(anciens)
        sources.append(tmp / "refus.json")
        sources[0].write_text(json.dumps(refus))
    subprocess.run(["java", "-Djava.io.tmpdir=" + dossier, "-cp", str(tmp / "tests.jar") + os.pathsep + cp,
                    "InventaireKt", args.assets.resolve(), tmp, *sources], cwd=tmp, check=True)
    donnees = json.loads((tmp / "donnees.json").read_text())

donnees["revision"] = args.revision
classes = args.classes / "fr/terminagotchi"
donnees["empreintes"] = {p.name: sha256(p.read_bytes()).hexdigest()
                         for nom in ("Shell", "Commandes", "Jeu", "Histoire", "Port")
                         for p in sorted(classes.glob(nom + "*.class"))
                         if p.stem in (nom, nom + "$Companion")}
lecons = donnees["lecons"]
groupes = {}
for l in lecons:
    groupes.setdefault(l["chapitre"], []).append(l)

def bilan(liste):
    compte = Counter(e["classe"] for l in liste for e in l["etapes"])
    return [len(liste), sum(compte.values()), compte["exercice"], compte["locale"], compte["refusée"]]

def ligne(nom, liste):
    return "| " + nom + " | " + " | ".join(map(str, bilan(liste))) + " |"

def exemple(e):
    cmd = escape(e["commande"], quote=False).replace("|", "&#124;").replace("\n", "↵")
    return f'<code>{cmd}</code> · {e["classe"]}'

parcours = [l for l in lecons if l["chapitre"] != "hors-chapitres"]
entieres = sum(bool(l["etapes"]) and all(e["classe"] != "refusée" for e in l["etapes"]) for l in parcours)
r = ["# Termina · Inventaire du catalogue Android", "",
     f'Référence déclarée `{args.revision}` · profil neuf · français · JVM hors ligne.',
     "Aucune commande de leçon exécutée. Le classement porte sur le modèle exact affiché, avant validation du dossier, des prérequis, des options et du résultat. Une commande refusée par les deux filtres peut avoir un traitement spécifique dans l’interface. Une étape qui attend un échec est signalée séparément.", "",
     f'{donnees["chapitres"]} chapitres · {entieres} leçons sur {len(parcours)} sans refus des filtres. '
    + 'Prérequis du Port manquants sur le profil neuf : ' + (", ".join(donnees["portManque"]) or "aucun") + ".", "",
    "| Chapitre | Leçons | Étapes | Shell.exercice | Commandes.locale | Refusées |",
     "|---|---:|---:|---:|---:|---:|",
     *(ligne(nom, ls) for nom, ls in groupes.items()), ligne("Chapitres seuls", parcours), ligne("Total catalogue", lecons), "",
     "## Œuf · hors total", "", *(f'- {exemple(e)}' for e in donnees["oeuf"])]
for nom, ls in groupes.items():
    r.extend(["", f"## {nom}", ""])
    for l in ls:
        r.extend([f'### {l["id"]} · {l["titre"]}', ""])
        for i,e in enumerate(l["etapes"], 1):
            indicateurs = [v for k,v in (("expert","expert"), ("echecAttendu","échec attendu"),
                ("reseauFacultatif","réseau facultatif"), ("verificationFichier","état à vérifier")) if e[k]]
            r.append(f"{i}. " + " · ".join([exemple(e), *indicateurs]))
        r.append("")
args.sortie.parent.mkdir(parents=True, exist_ok=True)
for ext,texte in [(".json",json.dumps(donnees, ensure_ascii=False, indent=2)),(".md","\n".join(r))]:
    Path(str(args.sortie) + ext).write_text(texte + "\n")
print("\n".join(r[:10 + len(groupes)]))

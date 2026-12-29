"""JVM Linux, Java 21, Kotlin 1.9.24 et org.json:json:20240303 (domaine public).
Depuis la racine : python3 tests/jvm/reprise_enfant.py /chemin/json-20240303.jar
Le test utilise uniquement un foyer temporaire, sans activité ni appareil.
"""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

src = Path("app/src/main/java/fr/terminagotchi")
jar = Path(sys.argv[1]).resolve()
if hashlib.sha256(jar.read_bytes()).hexdigest() != "3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed":
    raise ValueError("Dépendance JSON différente de la version attendue")
sources = [src / name for name in ("Onglets.kt", "Shell.kt", "Racine.kt")]
for source in sources:
    text = source.read_text()
    if any(term in text for term in ("ProcessBuilder", "Runtime.", ".exec(", "java.net")):
        raise RuntimeError(f"Source non isolée : {source.name}")

with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    test = tmp / "Reprise.kt"
    test.write_text(r'''
package fr.terminagotchi

import java.io.File
import java.nio.file.Files
import org.json.JSONObject

object Langue { const val courante = "fr" }
object Regles { fun premierMot(s: String) = s.substringBefore(' ') }
fun t(k: String, vararg p: Pair<String, Any?>) = k

fun main() {
    val base = File(".").canonicalFile
    val home = File(base, "maison").apply { check(mkdir()) }
    val terrain = File(home, "terrain_terminagotchi").apply { check(mkdir()) }
    val nid = File(terrain, "nid").apply { check(mkdir()) }
    val feuille = File(nid, "feuille").apply { writeText("vert") }
    val sauvegarde = File(home, "sauvegarde").apply { writeText("PARTIE_TEST") }
    val horsCamp = File(base, "autre").apply { check(mkdir()) }
    val temoin = File(horsCamp, "temoin").apply { writeText("HORS_TERRAIN") }
    val lien = File(terrain, "passage")
    Files.createSymbolicLink(lien.toPath(), horsCamp.toPath())
    var historique = listOf("echo ancienne")
    fun session() = Onglets({ Shell(home) }, { historique })
    try {
        val a = session()
        a.actif.shell.dossier = terrain
        val b = checkNotNull(a.ouvrir())
        b.shell.dossier = nid
        b.shell.precedent = terrain
        b.shell.code = 1
        b.shell.quai = true
        b.brouillon = "cat feu"
        b.noter("pwd")
        check(b.mettreDeCote("touch attente"))
        val json = a.etat()
        val r = session()
        check(r.reprendre(json, home))
        val actif = r.actif
        check(r.liste.map { it.numero } == listOf(1, 2) && actif.numero == 2)
        check(r.liste.first().shell.dossier == terrain && actif.shell.dossier == nid)
        check(actif.shell.quai && !r.liste.first().shell.quai)
        val ancienFormat = JSONObject(json)
        ancienFormat.getJSONArray("onglets").getJSONObject(1).remove("quaiSimule")
        val avant = session()
        check(avant.reprendre(ancienFormat.toString(),home) && !avant.actif.shell.quai)
        println("OK quai simulé par onglet, ancien format inactif")
        check(actif.shell.code == 1 && actif.shell.precedent == terrain)
        check(actif.brouillon == "cat feu" && actif.historique == listOf("echo ancienne", "pwd"))
        check(actif.attente.isEmpty() && !File(nid, "attente").exists())
        check(actif.shell.executer("cat feuille") == "vert")
        check(actif.shell.executer("cd -").endsWith("terrain_terminagotchi"))
        check(actif.shell.code == 0 && actif.shell.dossier == terrain)
        println("OK reprise de deux onglets, lecture et cd -, aucune commande rejouée")
        for (mauvais in listOf(null, "{", "{}", """{"onglets":[]}""")) {
            check(!r.reprendre(mauvais, home) && r.actif === actif)
        }
        for (cible in listOf(horsCamp, lien, File(terrain, "absent"))) {
            val ancien = JSONObject(json)
            ancien.getJSONArray("onglets").getJSONObject(1)
                .put("dossier", cible.path).put("precedent", cible.path)
            val refuge = session()
            check(refuge.reprendre(ancien.toString(), home))
            check(refuge.actif.shell.dossier == home && refuge.actif.shell.precedent == null)
            check(refuge.actif.shell.executer("ls") == "terrain_terminagotchi")
            check(!refuge.actif.shell.executer("cat terrain_terminagotchi/passage/temoin").contains("HORS_TERRAIN"))
            check(refuge.actif.shell.code != 0 && temoin.readText() == "HORS_TERRAIN")
        }
        check(sauvegarde.readText() == "PARTIE_TEST" && feuille.readText() == "vert")
        println("OK quatre états invalides, trois dossiers refusés, fichiers témoins inchangés")
        for (onglet in r.liste) {
            onglet.ecran = "ancienne sortie"
            onglet.brouillon = "ancienne saisie"
            check(onglet.mettreDeCote("pwd"))
        }
        historique = listOf("echo nouvelle")
        r.nouvellePartie(home)
        check(r.liste.none { it.shell.quai })
        check(r.liste.all { it.historique == historique && it.attente.isEmpty() &&
            it.shell.dossier == home && it.shell.precedent == null && it.shell.code == 0 })
        check(r.liste.all { it.ecran.isEmpty() && it.brouillon.isEmpty() }) {
            "Ancienne sortie ou saisie toujours présente après changement de partie"
        }
        check(!r.etat().contains("ancienne"))
        println("OK changement de partie sans reprise de texte ni de file de la précédente")
    } finally {
        Racine.dossier(home).walkTopDown().forEach { it.setWritable(true) }
    }
}
''')
    dest = tmp / "reprise.jar"
    cp = os.pathsep.join([str(jar), *filter(None, [os.getenv("KOTLIN_STDLIB")])])
    subprocess.run(["kotlinc", "-cp", cp, *sources, test, "-nowarn", "-d", dest], check=True)
    subprocess.run(["kotlin", "-cp", os.pathsep.join([str(dest), str(jar)]),
                    "fr.terminagotchi.RepriseKt"], cwd=tmp, check=True)

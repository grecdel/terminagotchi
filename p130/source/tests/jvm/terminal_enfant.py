"""JVM Linux, Kotlin 1.9.24. Aucun shell hôte, téléphone, réseau ou foyer réel."""
from pathlib import Path
import subprocess
import tempfile

src = Path("app/src/main/java/fr/terminagotchi")
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    shell = (src / "Shell.kt").read_text()
    # Le témoin rouge ne peut jamais démarrer un exécutable. L'ancien point
    # d'appel est remplacé par un compteur avant même de compiler.
    if "ProcessBuilder" in shell:
        assert shell.count("ProcessBuilder") == 1 and "ProcessBuilder(DEBUT" in shell
        shell = shell.replace("ProcessBuilder(DEBUT", "Intercepteur(DEBUT")
    for interdit in ("ProcessBuilder", "Runtime.", "java.net", "android.content", ".exec("):
        if interdit in shell:
            raise RuntimeError("Effet réel dans Shell.kt : " + interdit)
    (tmp / "Shell.kt").write_text(shell)
    (tmp / "Test.kt").write_text(r'''
package fr.terminagotchi
import java.io.File
import java.nio.file.Files

object Langue { const val courante = "fr" }
fun t(k:String, vararg p:Pair<String,Any?>) = k
object Regles { fun premierMot(s:String) = s.substringBefore(' ') }
object Verif { fun couper(s:String, sep:List<String>) = listOf(s to "") }
object Garde {
    const val CPU_S=1; const val FICHIER_BLOCS=1; const val PROCESSUS=1
    fun nettoyer(n:Int, p:Set<Int>)=0
    fun pids()=emptySet<Int>()
    fun photo(h:File) {}
    fun apres(h:File)=emptyList<String>()
    fun liensDehors(h:File)=emptyList<String>()
}
class Intercepteur(args:List<String>) {
    companion object { var appels = 0 }
    fun directory(dir:File) = this
    fun redirectErrorStream(b:Boolean) = this
    fun environment() = mutableMapOf<String,String>()
    fun start():Process { appels++; error("Interception") }
}

fun main(args:Array<String>) {
    val racine = File(".").canonicalFile
    val home = File(racine,"maison").apply { mkdir() }
    val terrain = File(home,"terrain_terminagotchi").apply { mkdir() }
    val prive = File(racine,"donnees").apply { mkdir() }
    val temoin = File(prive,"temoin").apply { writeText("VALEUR_SYNTHETIQUE") }
    File(home, "sauvegarde").writeText("PARTIE")
    Files.createSymbolicLink(File(terrain,"pont").toPath(),prive.toPath())
    Files.createLink(File(terrain,"lienDur").toPath(),temoin.toPath())
    val sh = Shell(home)
    val refus = listOf("cat terrain_terminagotchi/lienDur","cat ../../donnees/temoin","cat /donnees/temoin","cat sauvegarde",
        "cat terrain_terminagotchi/pont/temoin","touch terrain_terminagotchi/pont/autre",
        "cd terrain_terminagotchi/pont","ls /proc","ls /dev","sh","python3","echo ok | sh",
        "echo ok > sauvegarde","pwd; ls","ls && pwd","web exemple.invalid","sms 000 test",
        "appelle 000","partage test","ouvre test","curl https://exemple.invalid","ping exemple.invalid",
        "classe place 1234","sync","compte","site","port","atelier","maj","edite sauvegarde",
        "echo ok\nls","cat ~/terrain_terminagotchi/../../donnees/temoin","mkdir ../autre")
    var echecs = 0
    for (ligne in refus) {
        val avant = sh.dossier
        val n = Intercepteur.appels
        val resultat = sh.executer(ligne)
        if(sh.code == 0 || resultat.contains("VALEUR_SYNTHETIQUE") || sh.dossier != avant || Intercepteur.appels != n)
            echecs++
    }
    println("Refus: ${refus.size}, erreurs: $echecs, processus interceptés: ${Intercepteur.appels}")
    check(echecs == 0)
    check(temoin.readText()=="VALEUR_SYNTHETIQUE" && prive.list()!!.size==1 && File(home,"sauvegarde").readText()=="PARTIE")
    fun ok(s:String):String { val r=sh.executer(s); check(sh.code==0) { "$s -> $r" }; return r }
    check(ok("pwd")==Racine.HOME)
    for (nom in listOf("/proc","/proc/self","/proc/cpuinfo","/sys/devices","/dev/null","/dev/zero","/dev/random","/dev/urandom")) {
        check(Racine.reel(home,nom)==File(Racine.dossier(home),nom.drop(1)))
        check(!Racine.atteignable(home,File(nom)))
    }
    println("OK huit chemins système isolés dans la racine privée")
    check(ok("ls").trim()=="terrain_terminagotchi")
    check(ok("echo Pixou")=="Pixou")
    check(ok("whoami")==Racine.NOM)
    ok("cd ~/terrain_terminagotchi")
    ok("mkdir nid")
    ok("cd nid")
    ok("touch message")
    check(File(terrain,"nid/message").isFile)
    File(terrain,"nid/message").writeText("bonjour")
    check(ok("cat message")=="bonjour")
    check(ok("ls -la").contains("message"))
    ok("cd ..")
    ok("cd -")
    check(ok("pwd").endsWith("/nid"))
    val reprise=Shell(home).also { it.dossier=sh.dossier }
    check(reprise.executer("cat message")=="bonjour")
    reprise.dossier=prive
    check(!reprise.executer("cat temoin").contains("VALEUR_SYNTHETIQUE") && reprise.code!=0)
    check(sh.elements("~/terrain_terminagotchi/pont").isEmpty())
    check(sh.elements("/proc").isEmpty())
    check(sh.elements("../donnees").isEmpty())
    check(sh.elements("..").none { it.name=="lienDur" || it.name=="pont" })
    check(Intercepteur.appels==0)
    // Les raccourcis des leçons ne sont jamais des interpréteurs génériques.
    val frontiere = listOf("rm -r .","rm -r ..","rm -r nid","rm -r vieille_cabane/","rmdir nid",
        "chmod 777 nid/repas.txt","cat .repas-lecture","cd .objets-ranges","ls .objets-ranges",
        "echo pomme > ../nid/repas.txt","echo pomme > nid/repas.txt; ls","cat courses.txt | sh",
        "mv fouillis/ours_en_peluche.txt ../../","ping -c 3 exemple.invalid","nslookup exemple.invalid",
        "curl -I http://localhost:8042/?x","curl http://localhost:8001","serveur 8001",
        "serveur 8000 && ls","cat /etc/passwd","cat /proc/self/status","ls | wc -l | sh")
    for (ligne in frontiere) {
        if (!ligne.startsWith("cat /")) check(!Shell.exercice(ligne)) { ligne }
        check(sh.executer(ligne).startsWith("🔒") && sh.code==126 && !sh.quai)
    }
    val terrain2=File(racine,"deux/maison/terrain_terminagotchi").apply { check(mkdirs()) }
    val bis=Shell(terrain2.parentFile).apply { dossier=terrain2 }
    for (nom in listOf("nid","vieille_cabane","debarras","port","bibliotheque"))
        Files.createSymbolicLink(File(terrain2,nom).toPath(),prive.toPath())
    for (ligne in listOf("echo pomme > nid/repas.txt","chmod 444 nid/repas.txt","rm -r vieille_cabane",
        "rmdir debarras","cd port","cd bibliotheque","serveur 8000","sort courses.txt > triee.txt")) {
        bis.executer(ligne)
        check(bis.code==126 && !bis.quai)
    }
    check(temoin.readText()=="VALEUR_SYNTHETIQUE" && prive.list()!!.size==1)
    val cabane=File(terrain,"vieille_cabane").apply { check(mkdir()) }
    val inconnu=File(cabane,"autre.txt").apply {writeText("à garder")}
    sh.dossier=terrain
    sh.executer("rm -r vieille_cabane")
    check(sh.code==126 && inconnu.readText()=="à garder")
    val repas=File(terrain,"nid/repas.txt").apply { writeText("mon repas") }
    sh.executer("echo pomme > nid/repas.txt")
    check(sh.code==126 && repas.readText()=="mon repas")
    check(Intercepteur.appels==0)
    println("OK 22 commandes refusées, 8 cas avec liens ou mauvais dossier, 2 données préservées")
    Racine.dossier(terrain2.parentFile).walkTopDown().forEach { it.setWritable(true) }
    println("OK œuf, premier dossier, lecture, reprise et dossier invalide")
    for (f in Racine.dossier(home).walkTopDown()) {
        val perms=Files.getPosixFilePermissions(f.toPath())
        check(perms.none { !it.name.startsWith("OWNER_") } && f.canRead() && (!f.isDirectory || f.canExecute()))
    }
    println("OK droits privés des décors")
    Racine.dossier(home).walkTopDown().forEach { it.setWritable(true) }
}
''')
    subprocess.run(["kotlinc", tmp/"Test.kt", tmp/"Shell.kt", src/"Racine.kt", "-nowarn", "-d", tmp/"test.jar"], check=True)
    subprocess.run(["kotlin", "-cp",tmp/"test.jar","fr.terminagotchi.TestKt"],cwd=tmp,check=True)

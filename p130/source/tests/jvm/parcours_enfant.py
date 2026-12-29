"""JDK 17, classes release compilées, android.jar API 36, kotlin-stdlib et org.json.
Doublures de contexte Android, Log et Base64 NO_WRAP. Lancer depuis la racine du dépôt.
"""
import argparse
import hashlib
from pathlib import Path
import os
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
for nom in ("classes", "android", "stdlib", "json", "assets"):
    parser.add_argument("--"+nom, type=Path, required=True)
args = parser.parse_args()
if hashlib.sha256(args.json.read_bytes()).hexdigest() != "3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed":
    raise ValueError("org.json:json:20240303 attendu")
with tempfile.TemporaryDirectory() as dossier:
    tmp = Path(dossier)
    mocks = {
        "android/content/Context": """
        public abstract class Context {
            public abstract java.io.File getFilesDir();
            public abstract android.content.res.AssetManager getAssets();
            public abstract Context getApplicationContext();
            public SharedPreferences getSharedPreferences(String n, int m) {return null;}
        }""",
        "android/app/Activity": """
        public abstract class Activity extends android.content.Context {
            public void startActivity(android.content.Intent i) {throw new AssertionError("Intent");}
        }""",
        "android/content/res/AssetManager": """
        public abstract class AssetManager {
            public abstract java.io.InputStream open(String f) throws java.io.IOException;
        }""",
        "android/util/Base64": """
        public class Base64 {
            public static String encodeToString(byte[] value, int flags) {
                if (flags != 2) throw new AssertionError("NO_WRAP requis");
                return java.util.Base64.getEncoder().encodeToString(value);
            }
        }""",
        "android/util/Log": """
        public class Log {
            public static int i(String t,String s) {return 0;}
            public static int w(String t,String s) {return 0;}
            public static int e(String t,String s,Throwable e) {return 0;}
        }"""
    }
    for classe, contenu in mocks.items():
        cible = tmp / (classe + ".java")
        cible.parent.mkdir(exist_ok=True,parents=True)
        cible.write_text("package "+classe.rsplit("/",1)[0].replace("/",".")+";\n"+contenu)
    cp = os.pathsep.join(str(p.resolve()) for p in (tmp,args.classes,args.json,args.stdlib,args.android))
    subprocess.run(["javac","-cp",cp,"-d",tmp,*tmp.rglob("*.java")],check=True)
    # Le banc de référence utilise un chemin système pour sa cible de lien.
    # Substitution par un témoin temporaire, jamais de lecture d'un fichier hôte.
    reference = Path("tests/jvm/SanteSauvegarde.kt").read_text()
    reference = reference.replace('File("/etc/passwd").toPath()', 'File(dossier,"temoin").apply {writeText("fictif")}.toPath()')
    (tmp/"SanteSauvegarde.kt").write_text(reference)
    (tmp/"Parcours.kt").write_text(r"""
import fr.terminagotchi.*
import java.io.File
fun main(args:Array<String>) {
    // Garde du banc JDK 17, indépendante des gardes du jeu, active avant tout appel.
    val essais = java.util.concurrent.atomic.AtomicInteger()
    val cheminsInterdits=java.util.regex.Pattern.compile("^/(proc|sys|sdcard)(/.*)?$")
    val garde = object : SecurityManager() {
        override fun checkPermission(p: java.security.Permission) {
            if (p is java.net.SocketPermission) interdit()
        }
        private fun interdit(): Nothing {
            essais.incrementAndGet()
            throw AssertionError("Effet externe")
        }
        override fun checkRead(file:String) {
            if(cheminsInterdits.matcher(file).matches()) interdit()
        }
        override fun checkExec(cmd: String) { interdit() }
        override fun checkListen(port: Int) { interdit() }
        override fun checkConnect(host: String, port: Int) { interdit() }
    }
    System.setSecurityManager(garde)
    check(System.getSecurityManager() === garde)
    val langue=args[2]
    println("Profil de test $langue")
    val base = File(args[1],"profil-$langue").apply {check(mkdir())}
    val app = AppareilSS(base, File(args[0]))
    Langue.init(app)
    Langue.definir(langue)
    Parties.nouvelle(app)
    var j = Jeu(app)
    j.changerLangue(langue)
    check(Langue.courante==langue)
    j.nom = ""
    Intro.nouvellePartie(j)
    j.sauver()
    var shell = Shell(j.home)
    var commandes = Commandes(app, j, {shell.dossier})
    check(Recensement.requete("https://exemple.invalid/").has("erreur"))
    check(Recensement.serveur("https://exemple.invalid/").isEmpty())
    check(Place.demander("192.168.0.1",1234,org.json.JSONObject()) == null)
    check(Place.decouvrir("fictif") == null)
    check(Port.requete(80,"GET","/","exemple.invalid")==null)
    check(!Phare.allumer(80,Phare.Genre.PHARE,j) && Phare.actifs().isEmpty())
    val avant = Parties.fichierActif(app).readBytes()
    for (ligne in listOf("web exemple.invalid","sms 000 test","carte Paris","partage test","appelle 000",
        "sync","compte","site","serveur","curl","sh","atelier","edite","cat ../../temoin")) {
        check(commandes.executer(ligne)?.texte?.startsWith("🔒") == true)
    }
    check(avant.contentEquals(Parties.fichierActif(app).readBytes()))
    fun taper(cmd:String, attendu:Int=0):String {
        check(commandes.executer(cmd)==null) { "refus de $cmd" }
        if (cmd=="cat etagere_c/coin_poussiereux/livre_des_abysses.txt | grep Abyssor" ||
            cmd=="curl -s http://localhost:8042/eau | head -n 3") {
            check(Regles.piege(cmd) in Mission.detail(j)) { "Commande absente de la fiche complète : $cmd" }
            println("OK fiche intégrale, ${cmd.length} caractères")
        }
        Maison.placer(j,shell.dossier)
        val sortie=shell.executer(cmd)
        check(shell.code==attendu) {"$cmd -> $sortie dans ${shell.chemin()}"}
        Tour.apresCommande(j,cmd,colle=false,rappel=false,hasard=false,cwd=shell.dossier,code=shell.code)
        j.sauver()
        return sortie
    }
    for (s in listOf("pwd","ls","echo Pixou","whoami")) taper(s)
    check(Intro.faits(j)==listOf("pwd","ls","echo","whoami") && j.nom=="Pixou")
    if (!j.terrain.exists()) taper("mkdir terrain_terminagotchi")
    check(j.niveau >= 2)
    val debut = j.xp
    for (s in listOf("pwd","ls","cd ~","cd terrain_terminagotchi","ls","cd vestibule","ls",
        "cd /","ls","pwd","cd ~","cd ${Racine.HOME}/terrain_terminagotchi/vestibule")) taper(s)
    check(Histoire.faits(j).containsAll(listOf("t0","reveil1","racine"))) { "${Histoire.faits(j)} / ${j.etape}" }
    check(j.xp > debut && "Boussole" in j.skills)
    taper("cd ..")
    taper("mkdir nid")
    taper("touch nid/lit.txt")
    check(File(j.terrain,"nid/lit.txt").isFile)
    fun acquis(id:String) {
        check(id in Histoire.faits(j)) { "attendu $id, en cours ${Histoire.leconId(j)} / ${j.etape} / ${j.niveau}" }
        println("OK leçon $id")
    }
    acquis("nid0")
    val debutNid = Parties.fichierActif(app).readBytes()
    val position = j.etape
    val points = j.xp
    val refus = shell.executer("rmdir debarras")
    check(shell.code==126 && "ls" in refus && "indice" in refus && j.xp==points && j.etape==position)
    check(debutNid.contentEquals(Parties.fichierActif(app).readBytes()))
    println("OK erreur récupérable, étape et XP inchangées")
    for (s in listOf("mkdir debarras","rmdir debarras","rm -r vieille_cabane")) taper(s)
    acquis("debarras")
    for (s in listOf("echo pomme > nid/repas.txt","cat nid/repas.txt")) taper(s)
    acquis("nid1")
    taper("ls -a")
    taper("cat .mot_secret.txt")
    acquis("secrets")
    check(Port.manque(j).size==1)
    fun aile(id:String) {
        val cmd="aile $id"
        val r = commandes.executer(cmd) ?: error(cmd)
        Tour.apresCommande(j,cmd,false,false,false,shell.dossier,0)
        check(Histoire.chap(j)==id) { "$cmd : ${r.texte.take(150)}" }
        j.sauver()
    }
    fun verifierReprise() {
        val retour = Jeu(app)
        check(retour.nom=="Pixou" && retour.xp==j.xp && retour.total==j.total && Intro.faits(retour)==Intro.faits(j))
        check(Histoire.faits(retour)==Histoire.faits(j) && retour.skills==j.skills)
        check(Histoire.leconId(retour)==Histoire.leconId(j) && retour.etape==j.etape)
        j = retour
        commandes = Commandes(app,j,{shell.dossier})
    }
    verifierReprise()
    aile("bibliotheque")
    taper("cd ~/terrain_terminagotchi/bibliotheque")
    val livre="etagere_c/coin_poussiereux/livre_des_abysses.txt"
    check(livre in taper("find . -name \"*abysses*\""))
    check("Abyssor" in taper("cat $livre"))
    acquis("biblio0")
    check("pomme" in taper("grep pomme nid/repas.txt"))
    check(taper("head -n 3 $livre").lines().size==3)
    check(taper("wc -l $livre").toInt()>0)
    check("Abyssor" in taper("cat $livre | grep Abyssor"))
    if (Histoire.leconId(j)=="biblio1") check("TRESOR" in taper("grep -rn TRESOR ."))
    acquis("biblio1")
    for (s in listOf("ls | wc -l","echo banane > courses.txt","echo pomme >> courses.txt","echo cerise >> courses.txt")) taper(s)
    verifierReprise()
    val tri=listOf("banane","cerise","pomme")
    check(taper("sort courses.txt").trim().lines()==tri)
    acquis("tuyaux0")
    check(taper("cat courses.txt | grep pomme")=="pomme")
    taper("sort courses.txt > triee.txt")
    check(taper("cat triee.txt").trim().lines()==tri)
    acquis("tuyaux1")
    check(Port.ouvert(j))
    verifierReprise()
    aile("port")
    for(s in listOf("cd ~/terrain_terminagotchi/port","ls","cat panneau.txt")) taper(s)
    acquis("port0")
    for(s in listOf("hostname","ifconfig","ping -c 3 localhost")) check(taper(s).isNotBlank())
    acquis("port1")
    for(s in listOf("cat /etc/hosts","nslookup localhost","grep feu annuaire.txt")) check(taper(s).isNotBlank())
    acquis("port2")
    val u="http://localhost:8042"
    check("200" in taper("curl -I $u/"))
    check("eau" in taper("curl -s $u/eau | head -n 3"))
    taper("curl -o colis.html $u/feu")
    check("404" in taper("curl -I $u/volcan_perdu"))
    acquis("port3")
    taper("port teleporteur")
    taper("cat teleporteur.txt")
    acquis("port4")
    taper("echo \"Bienvenue sur mon quai\" > quai/index.html")
    taper("serveur 8000")
    val onglets=Onglets({Shell(j.home)},{emptyList()})
    onglets.actif.shell.dossier=shell.dossier
    onglets.actif.shell.quai=shell.quai
    onglets.actif.brouillon="curl http://localhost:8000"
    val etat=onglets.etat()
    val recree=Onglets({Shell(j.home)},{emptyList()})
    check(recree.reprendre(etat,j.home))
    shell=recree.actif.shell
    check(shell.quai && shell.dossier==File(j.terrain,"port"))
    check("Bienvenue" in taper(recree.actif.brouillon))
    taper("serveur stop")
    check(!shell.quai && Phare.actifs().isEmpty())
    acquis("port5")
    verifierReprise()
    val direct=args.getOrNull(3)=="direct"
    if (!direct) {
        aile("grenier")
        taper("cd ~/terrain_terminagotchi/grenier")
        check("ours_en_peluche" in taper("ls -R"))
        taper("mv fouillis/ours_en_peluche.txt ../nid/")
        acquis("grenier0")
        for(s in listOf("cd ..","cp nid/repas.txt nid/secours.txt","mv nid/secours.txt reserve.txt","rm reserve.txt")) taper(s)
        acquis("t4")
        aile("cave")
        for(s in listOf("cd ~/terrain_terminagotchi/cave","whoami","id")) taper(s)
        acquis("cave0")
        for(s in listOf("cd ..","ls -l nid","chmod 444 nid/repas.txt")) taper(s)
        verifierReprise()
        check("🔒" in taper("echo poire >> nid/repas.txt",1))
        check(File(j.terrain,"nid/repas.txt").readText().trim()=="pomme")
        check(File(j.terrain,"nid/repas.txt").canWrite())
        acquis("t3")
        for(s in listOf("cat /etc/hostname","ls /bin","ls /var/log","ls -l /etc/hostname")) taper(s)
        acquis("gardien")
        verifierReprise()
        check(commandes.executer("port sceau 1")!!.sansTour)
        aile("port")
        taper("cd ~/terrain_terminagotchi/port")
    }
    shell.documentsPort={ Port.documents(j) }
    check(Histoire.leconId(j)=="port6")
    fun sim(cmd:String,modele:String=cmd):String {
        val attendu=Histoire.leconCourante(j)!!.etapes[j.etape].cmd
        check(attendu==modele || attendu in setOf("port guide racine … feu","port sceau ?")) { "$cmd au lieu de $attendu" }
        val bandeau=Mission.ligne(j).orEmpty()
        val detail=Mission.detail(j)
        check(Regles.piege(attendu) in bandeau && Regles.piege(attendu) in detail) { bandeau }
        if(attendu=="ss -tln") check((if(langue=="fr") "Aucun port réel" else "No real port") in detail)
        println("Bandeau $langue ${Histoire.leconId(j)}.${j.etape} " + bandeau.replace("`","").length)
        check(Commandes.locale(cmd))
        Maison.placer(j,shell.dossier)
        val r=commandes.executer(cmd) ?: error(cmd)
        check(!r.sansTour) { "$cmd : " + r.texte }
        val lecon=Histoire.leconCourante(j)!!
        val echecAttendu=(lecon.id=="cit10" || lecon.chap.id in setOf("observatoire","temps","guilde")) && lecon.etapes[j.etape].echoue
        val codeAttendu = when {
            lecon.id=="som5" && j.etape==1 -> 2
            lecon.id=="som4" && j.etape==2 && Sommet.eboulis(Histoire.graine(j)).keys.any { ' ' in it } -> 123
            lecon.id=="som2" && j.etape==6 -> 2
            lecon.id=="som2" && j.etape==1 || lecon.id=="som1" && j.etape==7 -> 1
            echecAttendu || cmd.startsWith("diff ") || cmd=="sha256sum -c empreintes_tresor.sha256" -> 1
            else -> 0
        }
        check(r.code==codeAttendu) { "$cmd code " + r.code }
        Tour.apresCommande(j,cmd,false,false,false,shell.dossier,r.code)
        j.sauver()
        return r.texte
    }
    fun refuse(cmd:String) {
        val photo=Parties.fichierActif(app).readBytes()
        fun bilan()=listOf(j.xp,j.total,j.etape,Histoire.faits(j).toList(),Port.carnet(j),Port.eteints(j))
        val avantErreur=bilan()
        val r=commandes.executer(cmd) ?: error(cmd)
        check(r.sansTour && r.texte.startsWith(if(langue=="fr") "⚓ Port simulé" else "⚓ Simulated port")) {cmd}
        check(bilan()==avantErreur && photo.contentEquals(Parties.fichierActif(app).readBytes()))
    }
    for (cmd in listOf("curl -v http://exemple.invalid/","ss -tln | sh","port guide ../feu",
        "port sceau 2; id","port eteins camp","echo \"test\" > ../couches.txt","port guide racine "+"feu ".repeat(99))) {
        check(!Shell.exercice(cmd) && !Commandes.locale(cmd)) {cmd}
        check(commandes.executer(cmd)!!.texte.startsWith("🔒"))
    }
    refuse("port éteins roche")
    check("HTTP/1.1 200 OK" in sim("curl -v $u/"))
    check("TCP" in sim("port couches"))
    refuse("echo \"liaison reseau transport application\" > couches.txt")
    refuse("echo \"application transport autre reseau liaison\" > couches.txt")
    val ordre="application transport reseau liaison"
    val echo="echo \"$ordre\" > couches.txt"
    check(Regles.piege(echo) in Mission.ligne(j).orEmpty() && Regles.piege(echo) in Mission.detail(j)) {Mission.ligne(j).orEmpty()}
    sim(echo)
    acquis("port6")
    verifierReprise()
    check("couches.txt" in taper("ls") && taper("cat couches.txt").trim()==ordre)
    check(!File(shell.dossier,"couches.txt").exists())
    check("LISTEN" in sim("ss -tln"))
    check("127.0.0.1:8042" in sim("ss -tln | grep 8042"))
    sim("port carte")
    acquis("port7")
    check("TCP" in sim("ss -t"))
    check("UDP" in sim("ss -u"))
    val course=sim("port course")
    check("[1] [2] [3] [4] [5] [6]" in course && "[1] [4] [3] [6]" in course) {course}
    acquis("port8")
    check("via" in sim("port route"))
    check(sim("ping -c 3 127.0.0.1").lines().count{"ttl=" in it}==3)
    sim("port messager feu")
    sim("port eteins roche")
    verifierReprise()
    check("roche" in Port.eteints(j))
    refuse("port guide racine … feu")
    refuse("port guide racine roche feu")
    refuse("port guide racine plante")
    refuse("port guide racine feu")
    val long="racine camp racine camp racine plante poison ombre machine feu"
    check(Port.guider(long.split(' '),Port.eteints(j)).raison=="ttl")
    refuse("port guide $long")
    val route="port guide racine plante poison ombre machine feu"
    val o=recree.actif
    o.brouillon=route
    check(o.mettreDeCote(route) && o.annulerAttente()==1)
    check(o.attente.isEmpty() && o.brouillon.isEmpty() && !Port.dansCarnet(j,"guide"))
    sim(route)
    acquis("port9")
    val box=sim("port gardien")
    check("DHCP" in box && "203.0.113.7" in box) {box}
    acquis("port10")
    val liste=sim("port sceau")
    check((1..4).all{"  $it." in liste})
    val bon=Port.vraiSceau(Histoire.graine(j))
    verifierReprise()
    refuse("port sceau ?")
    refuse("port sceau 0")
    for(i in 1..4) if(i!=bon) refuse("port sceau $i")
    sim("port sceau $bon")
    acquis("port11")
    verifierReprise()
    check(Histoire.fini(j,"port") && Phare.actifs().isEmpty())
    val journal=taper("cat carnet_de_bord.txt")
    for(k in listOf("guide","sceau")) check("[$k]" in journal && Port.dansCarnet(j,k))
    val exploits=Recompenses.etat(j).getJSONObject("exploits")
    check(exploits.has("port.messager") && exploits.has("port.sceau"))
    println("OK port6–11, erreurs, annulation, reprise et récompenses")
    if (direct) {
        check(essais.get()==0)
        println("OK $langue port5 → port11 en continu avec reprises, zéro tentative réseau ou processus")
        return
    }
    // P1.3 : parcourir le catalogue du jeu, en résolvant uniquement les réponses interactives.
    shell.documentsPoste={PosteSimule.documents(j)}
    val boite=File(j.terrain,"salle_des_machines/vieux_carton.bin")
    check(!boite.exists())
    boite.writeText("témoin ancien")
    val pieces=listOf(
        "machines" to listOf("machines0","systeme1","systeme2"),
        "dortoir" to listOf("dortoir0","dortoir1"),
        "machinerie" to (0..6).map{"sm$it"},
        "controle" to (0..4).map{"ct$it"})
    val gr=Histoire.graine(j)
    val choix=mapOf(
        "machines coeurs ?" to "machines coeurs 4",
        "machines memoire ?" to "machines memoire 8",
        "machines monte 1 ? ? ? ? ? ?" to "machines monte 1 P1 C1 M1 S1 G0 A1",
        "machines interrupteurs ?" to "machines interrupteurs Pixel",
        "machines allume ?" to "machines allume "+Machines.bits(Machines.lettreDefi(j.nom).code),
        "machines reveil ? ? ? ? ?" to "machines reveil "+Machines.reveilReponse(gr).joinToString(" "),
        "machines orchestre ? ? ? ? ?" to "machines orchestre "+Machines.orchestre(gr).joinToString(" "){it.third.toString()},
        "machines range ? ? ? ?" to "machines range "+Machines.rangeBoites(gr).joinToString(" "){it.third},
        "controle path ?" to "controle path 3",
        "controle alertes ?" to "controle alertes "+Controle.nbAlertes(gr),
        "controle entrepot ?" to "controle entrepot "+Controle.caisseLourde(gr))
    val mesures=mapOf("free -h" to "8Gi","du -sh *" to "293K","df -h" to "16Gi",
        "uptime" to "1:15","getprop ro.product.model" to "Termina Pixel-4",
        "ps" to "42  R    termina","ps -A | wc -l" to "4","date" to "2030-01-01",
        "nproc" to "4","grep -c ^processor /proc/cpuinfo" to "4","echo -n A | xxd -b" to "01000001",
        "wc -c photo.bin" to "1048576","echo $$" to "42","head -3 /proc/$$/status" to "Pid: 42",
        "echo \$HOME" to Racine.HOME,"echo \$PATH | tr ':' '\\n'" to "/system/bin\n/jeu/bin\n/outils",
        "export COULEUR=bleu; sh -c 'echo \$COULEUR'" to "bleu",". ./sac_a_dos.sh; echo \$POSTE" to "controle",
        "logcat -d -t 5" to "I/Termina","grep -c ALERTE carnet_de_bord.log" to Controle.nbAlertes(gr).toString(),
        "du -sh entrepot/*" to "512 K  entrepot/"+Controle.caisseLourde(gr),"controle jauges" to "25 %")
    fun pause(cmd:String) {
        val fichier=Parties.fichierActif(app).readBytes()
        fun bilanPoste()=listOf(j.xp,j.total,j.etape,Histoire.faits(j).size,PosteSimule.cartonRange(j),
            Machines.carnet(j),Controle.registre(j))
        val b=bilanPoste()
        val r=commandes.executer(cmd) ?: error(cmd)
        check(r.sansTour && r.texte.substringAfter('\n').isNotBlank()) {"erreur acceptée $cmd"}
        check(b==bilanPoste() && fichier.contentEquals(Parties.fichierActif(app).readBytes()))
    }
    var controles=0
    fun bloquer(cmd:String) {
        check(!Shell.exercice(cmd) && !Commandes.locale(cmd)) {"filtre permissif $cmd"}
        check(commandes.executer(cmd)!!.texte.startsWith("🔒"))
        controles++
    }
    listOf("cat /proc/cpuinfo | sh","head -5 /proc/self/status","ls /proc/1/fd/*",
        "getprop ro.serialno","rm ../vieux_carton.bin","rm /etc/hosts","sleep 6","kill 42",
        "machines panne ../","machines conteneur lancer","controle vague","controle entrepot ../cartes_du_ciel",
        "curl https://exemple.invalid","ps -ef","sh -c id","web exemple.invalid","appelle 000",
        "echo -n a | xxd -b","ps -a | wc -l","echo \$home","echo \$USER","which sh","logcat -d",
        "export COULEUR=bleu; sh -c 'id'",". /sdcard/sac_a_dos.sh; echo \$POSTE",
        "machines interrupteurs Marie","echo $$ > /tmp/pid").forEach(::bloquer)
    pause("machines panne"); pause("machines conteneur")
    val rencontres=mutableSetOf<String>()
    for((chap,ids) in pieces) {
        aile(chap)
        pause("rm vieux_carton.bin")
        for(id in ids) {
            check(Histoire.leconId(j)==id) {"attendu $id, obtenu ${Histoire.leconId(j)}"}
            val etapes=Histoire.etapes(j,id)
            for((index,e) in etapes.withIndex()) {
                check(Histoire.leconId(j)==id && j.etape==index) {"$id.$index obtenu ${Histoire.leconId(j)}.${j.etape}"}
                val cmd=choix[e.cmd] ?: e.cmd
                check(Regles.piege(e.cmd) in Mission.detail(j)) {"fiche $id $cmd"}
                if (!Commandes.modelePoste(cmd.lowercase())) {
                    taper(cmd)
                    continue
                }
                for(suffixe in listOf("; id"," | sh"," && ps","\nps"," > ../temoin"," /sdcard/test")) bloquer(cmd+suffixe)
                if (e.cmd in choix) pause(e.cmd)
                when(cmd) {
                    "rm vieux_carton.bin" -> {
                        check("vieux_carton.bin" in taper("ls"))
                        o.brouillon=cmd
                        check(o.mettreDeCote(cmd) && o.annulerAttente()==1 && o.attente.isEmpty() && o.brouillon.isEmpty())
                        verifierReprise()
                        check(!PosteSimule.cartonRange(j))
                    }
                    "machines coeurs 4" -> { pause("machines coeurs 3"); pause("nproc") }
                    "machines memoire 8" -> { pause("machines memoire 2"); pause("free -h") }
                    "machines monte 1 P1 C1 M1 S1 G0 A1" -> { pause("machines monte 1"); pause("machines monte 1 P1 P1 M1 S1 G0 A1") }
                    "machines allume 01010000" -> pause("machines allume 00000000")
                    "machines reveil" -> verifierReprise()
                }
                val s=sim(cmd,e.cmd)
                check(s.startsWith("Simulation • Termina\n") && s.substringAfter('\n').isNotBlank()) {"sortie $cmd"}
                mesures[cmd]?.let { check(it in s) {"$cmd : $s"} }
                rencontres.add(e.cmd)
                println("OK modèle $langue $id.$index "+e.cmd)
                if(cmd=="rm vieux_carton.bin") {
                    verifierReprise()
                    check(PosteSimule.cartonRange(j) && "vieux_carton.bin" !in taper("ls"))
                    check(boite.readText()=="témoin ancien")
                    pause(cmd)
                }
                if(e.cmd in choix || cmd=="controle journal") verifierReprise()
                if(cmd=="controle journal") check(taper("cat carnet_de_bord.log").lines().count{" ALERTE " in it}==Controle.nbAlertes(gr))
            }
            acquis(id)
            verifierReprise()
        }
        if(chap=="machines" || chap=="dortoir") {
            val objet=if(chap=="machines") "ventilateur" else "boite_a_musique"
            val titre=if(chap=="machines") "mecanicien" else "veilleur"
            val xp=j.xp
            repeat(2) {
                check(Histoire.fini(j,chap) && Histoire.ailes(j).count{it==chap}==1)
                val q=Quetes.q(j)
                check(Quetes.liste(q,"objets").count{it==objet}==1 && Quetes.liste(q,"titres").count{it==titre}==1)
                val a=q.getJSONArray("souvenirs")
                check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)==chap && a.optJSONArray(it)?.optString(0)=="chap"}==1)
                commandes.executer("aile $chap")
                pause(if(chap=="machines") "getprop ro.product.model" else "date")
                verifierReprise()
                check(j.xp==xp)
            }
        }
        if(chap=="machinerie") check("[range]" in taper("cat carnet_de_la_salle.txt"))
        if(chap=="controle") check("[entrepot]" in taper("cat registre_du_poste.txt"))
    }
    check(Histoire.ouvert(j,"coeur") && Histoire.nbAiles(j)==5)
    check(boite.readText()=="témoin ancien")
    println("OK P1.3 $langue : ${rencontres.size} modèles distincts, $controles refus, annulation, reprise et récompenses uniques")
    // P1.4. Vérifier les effets puis les retrouver depuis le même terminal après rechargement.
    shell.documentsJeu={DocumentsJeu.documents(j)}
    shell.modeJeu={DocumentsJeu.mode(j,it)}
    val avantControles = controles
    val temoin=File(j.terrain,"temoin_p14.txt").apply { writeText("ABYSSOR\nfragment\n") }
    val vraiCoeur=File(j.terrain,"coeur/coeur_repare.txt")
    val glitchTemoin=File(j.terrain,"citadelle/faux.glitch").apply { writeText("ancien") }
    val ancienCsv=File(j.terrain,"donnees/collection.csv").apply { writeText("ancien csv") }
    check(!vraiCoeur.exists())
    val fictifs=mapOf("a" to "ABYSSOR ABYSSOR","b" to "Abyssor","c" to "ABYSSOR\nABYSSOR")
    check(DocumentsJeu.fichiersAvec(fictifs,"ABYSSOR")==listOf("a","c"))
    check(DocumentsJeu.chercher(mapOf("fragment/a" to "x","a/fragment" to "y","fragment2" to null),"fragment","")==listOf("a/fragment"))
    for (cmd in listOf("find / -name \"fragment*\"","find . -delete","find . -name \"*.glitch\" -exec sh",
        "grep -rl ABYSSOR / | wc -l","chmod 777 coeur/coeur_repare.txt","chmod 600 ../coffre.txt",
        "echo 1 >> coeur/reponse.txt","echo 2 > ../coeur/reponse.txt","echo 1 > /sdcard/reponse.txt",
        "echo 1 > coeur/../reponse.txt","collection --csv > /tmp/copie.csv","collection --csv > ../collection.csv",
        "cat /proc/self/status > coeur/coeur_repare.txt","citadelle chown root:root tour_de_guet.txt",
        "head -3 /etc/passwd","sh ronde.sh","donnees base /tmp/autre","umask 000")) bloquer(cmd)
    for (rel in listOf("../autre.txt","coeur/../test.txt","/tmp/fichier.txt","coeur/sous/test.txt")) {
        check(runCatching { DocumentsJeu.ecrire(j,rel,"test") }.isFailure)
    }
    pause("donnees base")
    val traces=Histoire.sourcesCoeur(j).filterKeys { it.endsWith("/griffure.txt") }.size
    check(traces in 3..6 && Histoire.tracesAbyssor(j)==traces)
    val reponses=mapOf("echo ? > coeur/reponse.txt" to "echo $traces > coeur/reponse.txt",
        "echo ? > intrus.txt" to "echo 203.0.113.66 > intrus.txt",
        "donnees combien ?" to "donnees combien 10","donnees shiny ?" to "donnees shiny 1")
    fun suspendre(cmd:String) {
        val docs=DocumentsJeu.documents(j)
        val sorties=DocumentsJeu.sorties(j)
        pause(cmd)
        check(docs==DocumentsJeu.documents(j) && sorties==DocumentsJeu.sorties(j)) {cmd}
    }
    fun annuler(cmd:String) {
        o.brouillon=cmd
        check(o.mettreDeCote(cmd) && o.annulerAttente()==1 && o.attente.isEmpty() && o.brouillon.isEmpty())
        val position=j.etape
        verifierReprise()
        check(j.etape==position)
    }
    fun corps(s:String)=s.removePrefix("Simulation • Termina\n").trimEnd()
    val lots=mapOf("coeur" to listOf("coeur0","coeur1","coeur2"),
        "citadelle" to (0..5).map{"cit$it"},"donnees" to (0..2).map{"dn$it"})
    for ((chap,ids) in lots) {
        aile(chap)
        suspendre("chmod 600 coffre.txt")
        for (id in ids) {
            val etapes=Histoire.etapes(j,id)
            for((k,e) in etapes.withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle : ${Histoire.leconId(j)}.${j.etape}"}
                val cmd=reponses[e.cmd] ?: e.cmd
                val interne=Commandes.modeleDocument(cmd)
                if (interne) {
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../copie"," /proc/version")) bloquer(cmd+fin)
                    if(e.cmd in reponses) suspendre(e.cmd)
                }
                when(cle) {
                    "coeur1.1" -> {
                        suspendre(cmd)
                        taper("cd ~/terrain_terminagotchi")
                        annuler(cmd)
                        check(!DocumentsJeu.repare(j))
                    }
                    "coeur2.2" -> { suspendre("echo 0 > coeur/reponse.txt"); suspendre(etapes[1].cmd) }
                    "cit4.3" -> { suspendre("echo 198.51.100.23 > intrus.txt"); suspendre(etapes[2].cmd) }
                    "cit5.2" -> { annuler(cmd); check(CitadelleSimulee.glitchs(j).size==6) }
                    "dn1.0" -> { annuler(cmd); check(!Donnees.csvOk(j)) }
                    "dn1.3" -> { suspendre("donnees combien 11"); suspendre(etapes[2].cmd) }
                    "dn2.4" -> { suspendre("donnees shiny 0"); suspendre(etapes[3].cmd) }
                }
                val captures=Explo.captures(j).toString()
                val sortie=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd)
                check(j.etape!=k || Histoire.leconId(j)!=id) {"aucune progression $cle $cmd : $sortie"}
                if (chap=="donnees") check(Explo.captures(j).toString()==captures)
                when(cle) {
                    "coeur0.1" -> check(sortie==Histoire.dire(j,"hist.meuble.message"))
                    "coeur0.2" -> check(".porte_secrete" in sortie)
                    "coeur1.0" -> check(sortie.lines().take(3)==Histoire.FRAGMENTS.map{"~/terrain_terminagotchi/$it"})
                    "coeur1.1" -> {
                        val contenu=Histoire.FRAGMENTS.joinToString("\n",postfix="\n"){taper("cat $it").trimEnd()}
                        check(contenu==taper("cat coeur/coeur_repare.txt") && !DocumentsJeu.protege(j))
                    }
                    "coeur1.2" -> {
                        check(DocumentsJeu.protege(j) && "-r--r--r--" in taper("ls -l coeur/coeur_repare.txt"))
                        suspendre(Histoire.etapes(j,"coeur1")[1].cmd)
                        check(runCatching { DocumentsJeu.ecrire(j,"coeur/coeur_repare.txt","x") }.isFailure)
                    }
                    "coeur2.0" -> check("Abyssor" in sortie)
                    "coeur2.1" -> check(sortie.toInt()==traces)
                    "coeur2.2" -> check(taper("cat coeur/reponse.txt").trim().toInt()==traces)
                    "cit0.2","dn0.2" -> check(sortie.isNotBlank())
                    "cit1.0" -> check("-rw-r--r--" in sortie)
                    "cit1.1" -> check("-rw-------" in taper("ls -l coffre.txt"))
                    "cit1.2" -> check("-rwxr--r--" in taper("ls -l ronde.sh"))
                    "cit2.1" -> check("veilleurs:x:2001:gardien,sentinelle" in sortie)
                    "cit2.2" -> check(CitadelleSimulee.tourConfiee(j) && "[chown]" in taper("cat "+Citadelle.CARNET))
                    "cit3.0" -> check(sortie=="0077")
                    "cit3.1" -> check("-rw-------" in taper("ls -l carnet_secret.txt"))
                    "cit3.2" -> check("600" in sortie)
                    "cit4.0" -> check(sortie.lines()==Citadelle.journal().takeLast(5))
                    "cit4.1" -> check(sortie=="52")
                    "cit4.2" -> check(sortie=="2 198.51.100.23\n50 203.0.113.66")
                    "cit4.3" -> check(taper("cat intrus.txt").trim()=="203.0.113.66")
                    "cit5.0","cit5.1" -> check(sortie.lines().size==4+k && sortie.lines().all{it.endsWith(".glitch")})
                    "cit5.2" -> check(CitadelleSimulee.glitchs(j).isEmpty() && glitchTemoin.readText()=="ancien")
                    "dn1.0" -> check(Donnees.csvOk(j))
                    "dn1.1" -> { val csv=taper("cat collection.csv").trimEnd().lines(); check(csv.size==11 && sortie.lines()==csv.take(3)) }
                    "dn1.2" -> check(sortie=="11 collection.csv")
                    "dn1.3" -> check(Donnees.dansCarnet(j,"combien"))
                    "dn1.4" -> check(taper("cat forces.txt").trimEnd().lines().size==10)
                    "dn1.5" -> check(sortie.lines().size==3)
                    "dn1.6" -> check(Donnees.top3Ok(j) && taper("cat top3.txt").trimEnd()=="41 Tritonnet\n39 Krillou\n37 Cailloute")
                    "dn2.0" -> check("shiny" in taper("cat colonnes.txt"))
                    "dn2.1" -> check(sortie.lines()==Donnees.colonnes)
                    "dn2.2" -> check(sortie.lines().sumOf { it.substringBefore(' ').toInt() }==10)
                    "dn2.3" -> check(sortie=="1")
                    "dn2.4" -> check(Donnees.dansCarnet(j,"shiny"))
                    "dn2.5" -> check(Donnees.nomsTypesOk(j))
                    "dn2.6" -> check(sortie.lines()==taper("cat noms.txt").lines().zip(taper("cat types.txt").lines()).take(5).map{it.first+":"+it.second})
                }
                if (interne) println("OK P14 $langue $cle "+e.cmd)
                val avantReprise=DocumentsJeu.documents(j)
                verifierReprise()
                check(avantReprise==DocumentsJeu.documents(j)) {"reprise $cle"}
            }
            acquis(id)
        }
        if(chap=="coeur") {
            val xp=j.xp
            repeat(2) {
                val q=Quetes.q(j)
                check(Histoire.fini(j,chap) && Histoire.ailes(j).count{it==chap}==1)
                check(Quetes.liste(q,"objets").count{it=="couronne"}==1 && Quetes.liste(q,"titres").count{it=="heros"}==1)
                val a=q.getJSONArray("souvenirs")
                check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="coeur" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
                commandes.executer("aile coeur")
                suspendre("echo $traces > coeur/reponse.txt")
                verifierReprise()
                check(j.xp==xp)
            }
        }
    }
    check(ancienCsv.readText()=="ancien csv" && glitchTemoin.readText()=="ancien" && !vraiCoeur.exists())
    check(temoin.readText()=="ABYSSOR\nfragment\n" && !File(j.terrain,"coeur/reponse.txt").exists())
    check(!File(j.terrain,"citadelle/intrus.txt").exists() && !File(j.terrain,"donnees/top3.txt").exists())
    println("OK P1.4 $langue : ${controles-avantControles} refus, 3 annulations, reprise, récompense unique et témoins intacts")
    fun parcoursAtelier() {
        val debut=controles
        val rc=File(j.home,".tgrc").apply { writeText("témoin fictif") }
        val script=File(j.terrain,"atelier/miam.sh").apply { writeText("leurre") }
        val jeuVirtuel=File(j.terrain,"jeu")
        check(!jeuVirtuel.exists())
        for(cmd in listOf("doom","edite","edite ../carte.txt","edite /tmp/carte.txt","edite carte.txt 1 1; sh",
            "edite reglages.txt vie=4 && id","sh ../miam.sh","sh ~/miam.sh","sh miam.sh | sh","sh -c miam",
            "echo miam > ~/.tgrc","echo miam > miam.sh","source ~/.tgrc","miam()","for","if","apercu /proc",
            "cat ../../miam.sh","curl https://example.invalid","appelle 000")) bloquer(cmd)
        suspendre("miam")
        aile("atelier")
        val ids=listOf("atelier0","scripts0","scripts1","scripts2","createur0","createur1","createur2")
        fun retour() {
            val position=j.etape
            val lieu=shell.dossier
            taper("cd ..")
            verifierReprise()
            suspendre(Histoire.leconCourante(j)!!.etapes[position].cmd)
            taper("cd -")
            check(shell.dossier==lieu && j.etape==position)
        }
        var plan=""
        for(id in ids) {
            for ((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) { "attendu $cle, obtenu ${Histoire.leconId(j)}.${j.etape}" }
                val cmd=e.cmd
                val local=Commandes.modeleRecette(cmd)
                if (local) {
                    for (fin in listOf("; id"," | sh","\nls"," && pwd"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    check(Regles.piege(cmd) in Mission.detail(j))
                }
                var saisie=cmd
                when(cle) {
                    "scripts0.0" -> {
                        suspendre("sh miam.sh")
                        check(!shell.existe("miam.sh") && shell.executer("cat miam.sh").startsWith("🔒"))
                        check(!Recettes.recette(j))
                        annuler(cmd)
                        retour()
                    }
                    "scripts0.2" -> {
                        // Une copie abîmée doit revenir à la création, même en présence du leurre.
                        val copie=Jeu(app)
                        DocumentsJeu.ecrire(copie,Recettes.SCRIPT,"invalide")
                        check(Terrain.reparerLecon(copie).second && copie.etape==0 && script.readText()=="leurre")
                        aile("donnees")
                        suspendre(cmd)
                        verifierReprise()
                        aile("atelier")
                        check(Histoire.leconId(j)==id && j.etape==k)
                        val vrai=DocumentsJeu.sorties(j).getValue(Recettes.SCRIPT)
                        DocumentsJeu.ecrire(j,Recettes.SCRIPT,"echo autre\n")
                        suspendre(cmd)
                        DocumentsJeu.ecrire(j,Recettes.SCRIPT,vrai)
                    }
                    "scripts1.0" -> {
                        val copie=Jeu(app)
                        DocumentsJeu.ecrire(copie,Recettes.SCRIPT,"")
                        Terrain.reparerLecon(copie)
                        check(Recettes.recette(copie) && !Recettes.fonction(copie))
                        suspendre("miam")
                        annuler(cmd)
                    }
                    "scripts1.1" -> {
                        check(taper("cat carnet.txt").trim()=="miam() { echo \"Miam !\"; }")
                        suspendre(Histoire.etapes(j,"scripts1")[0].cmd)
                        retour()
                    }
                    "scripts2.1" -> {
                        val vrai=DocumentsJeu.sorties(j).getValue(Recettes.SCRIPT)
                        DocumentsJeu.ecrire(j,Recettes.SCRIPT,"")
                        check(corps(commandes.executer(cmd)!!.texte)=="non")
                        DocumentsJeu.ecrire(j,Recettes.SCRIPT,vrai)
                    }
                    "createur0.0" -> {bloquer("doom"); suspendre("edite carte.txt")}
                    "createur1.0","createur2.0" -> {
                        retour()
                        suspendre(cmd)
                        val aide=commandes.executer(cmd)!!.texte
                        if (id=="createur1") {
                            check("3 2" in aide)
                            for (xy in listOf("0 0","1 1","4 2","5 3","9 9")) suspendre("$cmd $xy")
                            check(!Recettes.planValide(plan.replace("#C....#","#C#...#").replace("#..#B.#","##.#B.#")))
                            saisie="$cmd 3 2"
                        } else {
                            check("vie=4" in aide)
                            for (n in listOf(0,3,6,9)) suspendre("$cmd vie=$n")
                            saisie="$cmd vie=4"
                        }
                        annuler(saisie)
                        suspendre("apercu")
                    }
                }
                val sortie=if(local) corps(sim(saisie,cmd)) else taper(cmd)
                check(Histoire.leconId(j)!=id || j.etape!=k) {"bloqué $cle $sortie"}
                when(cle) {
                    "atelier0.1" -> {
                        check("apercu" in sortie && "edite" in sortie && "git" !in sortie)
                        check((if (langue=="fr") "Écris" else "Write") in sortie)
                        check("git" !in Histoire.dire(j,"hist.atelier.debut"))
                    }
                    "scripts0.0" -> check(shell.existe("miam.sh") && shell.elements().count{it.name=="miam.sh"}==1)
                    "scripts0.1" -> check(sortie=="echo \"Miam !\"\n")
                    "scripts0.2","scripts1.1" -> check(sortie=="Miam !")
                    "scripts1.0" -> check(Recettes.fonction(j))
                    "scripts2.0" -> check(sortie=="Miam 1\nMiam 2\nMiam 3")
                    "scripts2.1" -> check(sortie=="oui")
                    "createur0.0" -> check("♥♥♥ ·" in sortie && sortie.endsWith("= 6"))
                    "createur0.1" -> {
                        check(shell.dossier==jeuVirtuel && !jeuVirtuel.exists())
                        val reprise=Onglets({Shell(j.home).also { it.documentsJeu={DocumentsJeu.documents(j)} }})
                        check(reprise.reprendre(recree.etat(),j.home) && reprise.actif.shell.dossier==jeuVirtuel)
                        check(taper("ls").lines()==listOf("carte.txt","reglages.txt"))
                        for (x in listOf("touch bidon","mkdir test","cat autre.txt")) {
                            shell.executer(x)
                            check(shell.code==126)
                        }
                    }
                    "createur0.2" -> {plan=sortie; check(Recettes.planValide(plan))}
                    "createur1.0" -> {
                        check(Recettes.planChange(j) && taper("cat carte.txt")==plan.replace("#..#B.#","#...B.#"))
                        suspendre(saisie)
                    }
                    "createur1.1" -> check("#...B.#" in sortie && "♥♥♥ ·" in sortie)
                    "createur2.0" -> check(Recettes.vieChangee(j) && taper("cat reglages.txt")=="vie=4\n")
                    "createur2.1" -> check("#...B.#" in sortie && "♥♥♥♥ ·" in sortie)
                }
                val docs=Recettes.documents(j)
                verifierReprise()
                check(Recettes.documents(j)==docs && rc.readText()=="témoin fictif" && script.readText()=="leurre")
                check(!jeuVirtuel.exists() && !File(j.terrain,"nid/miam.sh").exists())
                if(local) println("OK P15 $langue $cle $cmd")
            }
            acquis(id)
        }
        val xp=j.xp
        repeat(2) {
            commandes.executer("aile atelier")
            suspendre("apercu")
            verifierReprise()
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.fini(j,"atelier") && Histoire.ailes(j).count{it=="atelier"}==1 && j.xp==xp)
            check(Quetes.liste(q,"objets").count{it=="robot_jouet"}==1 && Quetes.liste(q,"titres").count{it=="inventeur"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="atelier" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.5 $langue : ${controles-debut} refus, 4 annulations, 4 retours, 16 reprises, édition et récompense unique")
    }
    parcoursAtelier()
    fun donneesAvancees() {
        val avant=controles
        val dir=File(j.terrain,"donnees")
        val temoin=File(dir,"carnet_du_soigneur.txt").apply{ writeText("leurre") }
        val baseTemoin=File(dir,"collection.db").apply{ writeText("aucune base") }
        val captures=Explo.captures(j).toString()
        for (cmd in listOf("awk '{print}' /proc/version","sed -i 's/a/b/' ../x","sed 's/a/b/e' carnet_du_soigneur.txt",
            "diff /etc/passwd carnet_corrige.txt","sqlite3 collection.db .shell","sqlite3 /tmp/base .tables",
            "sqlite3 collection.db \"SELECT * FROM creatures;\"","sqlite3 collection.db .read","donnees sql ../nom",
            "donnees moyenne NaN","donnees etendue -17","donnees moyenne 32.5; id","xargs touch","tee rapport.txt",
            "echo test > rapport.txt","curl https://example.invalid","sh","appelle 000")) bloquer(cmd)
        suspendre("donnees copiste")
        aile("donnees")
        suspendre("donnees copiste")
        taper("cd ~/terrain_terminagotchi/donnees")
        val csv=taper("cat collection.csv")
        val table=csv.trimEnd().lines()
        val noms=table.drop(1).map{it.substringBefore(',')}.distinct().sorted()
        val top=table.drop(1).sortedByDescending{it.split(',')[3].toInt()}.take(3)
        check(noms.size==9 && table.size==11)
        val mots=mapOf("dn4.4" to if(langue=="fr") "32,5" else "32.5","dn4.6" to "34","dn4.8" to "17",
            "dn6.6" to if(langue=="fr") "feu" else "poison")
        val mauvais=mapOf("dn4.4" to "31","dn4.6" to "33","dn4.8" to "18","dn6.6" to "eau")
        var source=""
        var corrige=""
        var rapport=""
        fun lecture(nom:String)=taper("cat $nom")
        for (id in listOf("dn3","dn4","dn5","dn6")) {
            val etapes=Histoire.etapes(j,id)
            for ((k,e) in etapes.withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) { "$cle obtenu ${Histoire.leconId(j)}.${j.etape}" }
                val cmd=when {
                    "/?/?/" in e.cmd -> e.cmd.replace("/?/?/","/Gluopi/Gloupi/")
                    cle in mots -> e.cmd.replace("?",mots.getValue(cle))
                    else -> e.cmd
                }
                val interne=cle!="dn3.1"
                if(interne) {
                    check(Commandes.modeleLabo(cmd)==e.cmd) {cmd}
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../copie"," /proc/version")) bloquer(cmd+fin)
                    if('?' in e.cmd) {
                        suspendre(e.cmd)
                        suspendre(if(cle in mauvais) e.cmd.replace("?",mauvais.getValue(cle)) else cmd.replace("Gluopi","Gloupi"))
                    }
                }
                if(cle in setOf("dn3.3","dn3.6","dn4.5","dn5.3","dn5.5","dn6.0")) annuler(cmd)
                when(cle) {
                    "dn3.0" -> {
                        val original=DocumentsJeu.sorties(j)
                        DocumentsJeu.ecrire(j,"donnees/collection.csv",csv.replace("Gloupi","../nom"))
                        suspendre(cmd)
                        DocumentsJeu.ecrire(j,"donnees/collection.csv",csv)
                        check(DocumentsJeu.sorties(j)==original)
                    }
                    "dn3.4" -> {
                        val copie=Jeu(app)
                        DocumentsJeu.ecrire(copie,"donnees/carnet_corrige.txt",source)
                        check(Commandes(app,copie,{shell.dossier}).executer(cmd)!!.sansTour)
                    }
                    "dn3.6" -> check(lecture("carnet_du_soigneur.txt")==source)
                    "dn4.4","dn5.5" -> {
                        taper("cd ..")
                        suspendre(cmd)
                        verifierReprise()
                        taper("cd -")
                        check(shell.dossier==dir && j.etape==k)
                    }
                    "dn5.3" -> check(!shell.existe("enclos"))
                    "dn5.5" -> {suspendre("donnees bilan");check(lecture("rapport.txt")==rapport)}
                    "dn6.0" -> check(!shell.existe("collection.db"))
                    "dn6.6" -> {
                        suspendre(etapes[5].cmd)
                        val copie=Jeu(app)
                        copie.module("tablesSimulees").put("donnees/collection.db","incomplet")
                        check(!DonneesTables.prete(copie) && Commandes(app,copie,{shell.dossier}).executer(cmd)!!.sansTour)
                    }
                }
                val sortie=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd)
                check(Histoire.leconId(j)!=id || j.etape!=k) { "bloqué $cle : $sortie" }
                when(cle) {
                    "dn3.0" -> check("Gluopi" in sortie && "Gloupi" in sortie)
                    "dn3.1" -> {
                        source=sortie
                        check(source.split("Gluopi").size==5)
                        corrige=source.replace("Gluopi","Gloupi")
                    }
                    "dn3.2" -> {
                        check(sortie==source.trimEnd().lines().joinToString("\n"){it.replaceFirst("Gluopi","Gloupi")})
                        check(sortie.split("Gluopi").size==2 && lecture("carnet_du_soigneur.txt")==source)
                    }
                    "dn3.3" -> check(lecture("carnet_corrige.txt")==corrige && lecture("carnet_du_soigneur.txt")==source)
                    "dn3.4" -> {
                        val lignes=sortie.lines()
                        check(lignes.filter{it.startsWith("< ")}.map{it.drop(2)}==source.lines().filter{"Gluopi" in it})
                        check(lignes.filter{it.startsWith("> ")}.map{it.drop(2)}==corrige.lines().filter{"Gloupi" in it})
                    }
                    "dn3.5" -> check(sortie.lines()==corrige.lines().subList(1,4))
                    "dn3.6" -> check(lecture("carnet_du_soigneur.txt")==corrige && lecture("carnet_corrige.txt")==corrige)
                    "dn4.0" -> check("NR" in sortie && Donnees.dansCarnet(j,"calcul"))
                    "dn4.1" -> check(sortie=="nom attaque\nGloupi 26\nBraisillon 33\nPlumange 35\nGloupi 24")
                    "dn4.2" -> check(sortie=="325")
                    "dn4.3","dn6.8" -> check(sortie=="32.5")
                    "dn4.4","dn4.6","dn4.8","dn6.6" -> check(Donnees.dansCarnet(j,cmd.split(' ')[1]))
                    "dn4.5" -> check(lecture("attaques.txt").trimEnd().lines().map{it.toInt()}==listOf(24,26,27,28,33,35,35,37,39,41))
                    "dn4.7" -> check(sortie=="24\n41")
                    "dn5.0" -> check("tee" in sortie)
                    "dn5.1" -> check(sortie.lines()==table.filter{"eau" in it || "glace" in it})
                    "dn5.2" -> check(sortie==noms.joinToString(" "))
                    "dn5.3" -> {
                        check(shell.existe("enclos") && "enclos" in taper("ls").lines())
                        check(taper("ls enclos").lines()==noms.map{"$it.txt"})
                        check(lecture("enclos/Gloupi.txt")=="")
                        for(x in listOf("touch enclos/faux.txt","mkdir enclos/faux","cat enclos/inconnu")) {
                            shell.executer(x); check(shell.code==126)
                        }
                    }
                    "dn5.4" -> {rapport=lecture("rapport.txt");check(sortie.lines()==top && rapport==sortie+"\n")}
                    "dn5.5" -> check(lecture("rapport.txt")==rapport+"moyenne 32.5\n")
                    "dn5.6" -> check(lecture("certificat_du_savant.txt").trimEnd()==sortie && "32.5" in sortie && "41" in sortie)
                    "dn6.0" -> check(DonneesTables.prete(j) && "[especes]" in lecture("collection.db"))
                    "dn6.1" -> check(sortie=="creatures  especes")
                    "dn6.2" -> check("CREATE TABLE" in sortie && "attaque" in sortie)
                    "dn6.3" -> check(sortie=="Tritonnet|41\nKrillou|39\nCailloute|37")
                    "dn6.4" -> check(sortie=="Tritonnet|lagon") {sortie}
                    "dn6.5" -> check(sortie=="feu|2\nplante|2\npoison|2\nciel|1\neau|1\nglace|1\nroche|1") {sortie}
                    "dn6.7" -> check(sortie=="Gloupi|marais\nBraisillon|volcan\nPlumange|nuage\nGloupi|marais\nCailloute|montagne") {sortie}
                }
                val documents=DonneesSimulees.documents(j)
                verifierReprise()
                check(DonneesSimulees.documents(j)==documents && Explo.captures(j).toString()==captures)
                check(temoin.readText()=="leurre" && baseTemoin.readText()=="aucune base" && ancienCsv.readText()=="ancien csv")
                check(!File(dir,"enclos").exists() && !File(dir,"rapport.txt").exists() && !File(dir,"carnet_corrige.txt").exists())
                if(interne) println("OK P16 $langue $cle "+e.cmd)
            }
            acquis(id)
        }
        val xp=j.xp
        repeat(2) {
            commandes.executer("aile donnees")
            suspendre("donnees bilan")
            verifierReprise()
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.fini(j,"donnees") && Histoire.ailes(j).count{it=="donnees"}==1 && j.xp==xp)
            check(Quetes.liste(q,"objets").count{it=="boulier"}==1 && Quetes.liste(q,"titres").count{it=="savant_des_donnees"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="donnees" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.6 $langue : ${controles-avant} refus, 6 annulations, 2 retours, 32 reprises, récompense unique")
    }
    donneesAvancees()
    fun citadelleEtForge() {
        val initial=controles
        val cit=File(j.terrain,"citadelle")
        val forge=File(j.terrain,"forge")
        val leurre=File(cit,"cadeau.sh").apply {writeText("leurre inerte")}
        val recette=File(forge,"cabane.sh").apply {writeText("faux script")}
        val copie=File(cit,"coffre_de_secours.tar").apply {writeText("leurre")}
        suspendre("ps")
        val parc=File(cit,"parchemins").apply{mkdirs()}
        val verrou=File(parc,"ancien.verrou").apply{writeText("témoin")}
        suspendre("kill 4242") // identifiant unique réservé à ct7, sans effet dans la Citadelle
        for (x in listOf("kill -9 4242","kill 1","kill 04242","kill 4242 4249 4444","ps aux","sh cadeau.sh",
            "chmod +x cadeau.sh","rm -f bac_a_sable/tresor_*.txt","rm -f ../parchemins/*.verrou","rm -rf parchemins",
            "tar xf ../coffre_de_secours.tar","tar cf coffre_de_secours.tar /","sha256sum /etc/passwd","sha256sum -c /tmp/empreintes",
            "echo couronne > ../altere.txt","sh ../cabane.sh","sh cabane.sh autre","echo x > cabane.sh","sh salut.sh Tom",
            "forge serveur 8642","forge publier ailleurs","forge tours -1","curl https://example.invalid","appelle 000")) bloquer(x)
        fun lire(nom:String)=taper("cat $nom")
        val objets=Citadelle.parchemins()
        var cadeau=""
        var numero=""
        var contenu=""
        var faveur=""
        val ids=listOf("cit6","cit7","cit8","cit9","fo0","fo1","fo2","fo3")
        val (a,z)=Forge.toursQuestion(Histoire.graine(j))
        val solutions=mapOf("cit7.1" to if(langue=="fr") "4242 4249" else "4249 4242",
            "cit8.2" to "couronne","fo3.2" to "2","fo3.8" to (z-a+1).toString())
        suspendre("citadelle tableau")
        suspendre("kill 4242 4249")
        for(id in ids) {
            if(id=="cit6") {
                aile("citadelle")
                suspendre("grep rm cadeau.sh")
                taper("cd ~/terrain_terminagotchi/citadelle")
                check("-rwxr-xr-x" in taper("ls -l cadeau.sh"))
            }
            if(id=="fo0") {
                check(Histoire.leconId(j)=="cit10" && !Histoire.fini(j,"citadelle"))
                check(Histoire.chercherChapitre("forge")=="forge" && Histoire.chercherChapitre("atelier")=="atelier")
                aile("forge")
                suspendre("citadelle tableau")
                suspendre("kill 4242 4249")
            }
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) { "$cle obtenu ${Histoire.leconId(j)}.${j.etape}" }
                val cmd=solutions[cle]?.let{e.cmd.replace("?",it)} ?: e.cmd
                val interne=cle!="cit6.0" && id!="fo0" && cle!="fo1.4"
                if (interne) {
                    check(Commandes.modeleDocument(cmd)) {cmd}
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    if(cle in solutions) suspendre(e.cmd)
                }
                if(cle in setOf("cit6.2","cit7.1","cit9.0","cit9.1","cit9.2","fo1.3","fo1.5","fo2.6","fo3.5"))
                    annuler(cmd)
                when(cle) {
                    "cit6.2","cit9.1","fo2.4" -> {
                        val lieu=shell.dossier
                        taper("cd ..")
                        suspendre(cmd)
                        verifierReprise()
                        taper("cd -")
                        check(shell.dossier==lieu && j.etape==k)
                    }
                    "cit7.1" -> {
                        suspendre("kill 4242 4242")
                        suspendre("kill 4242 9999")
                        suspendre("citadelle ps")
                        check(commandes.executer("citadelle ps")!!.texte==numero && !GardeSimulee.calmes(j))
                    }
                    "cit8.2" -> suspendre("echo carte > altere.txt")
                    "cit9.0" -> {
                        suspendre("tar xf coffre_de_secours.tar")
                        for((rel,texte) in objets) check(lire(rel)==texte)
                    }
                    "fo1.1" -> suspendre("sh cabane.sh")
                    "fo1.5" -> {
                        val autre=Jeu(app)
                        autre.module("forgeSimulee").put("cabane.sh","test")
                        check(Commandes(app,autre,{shell.dossier}).executer(cmd)!!.sansTour && !Forge.cabaneOk(autre))
                    }
                    "fo3.2" -> {suspendre("forge code");suspendre("forge code 0")}
                    "fo3.8" -> {
                        suspendre("forge tours")
                        suspendre("forge tours 999")
                        val question=commandes.executer("forge tours")!!.texte
                        check(a.toString() in question && z.toString() in question) {question}
                    }
                }
                if(cle=="cit9.1") {
                    val autre=Jeu(app)
                    autre.module("gardeSimulee").getJSONObject("archive").put(objets.keys.first(),"incomplet")
                    check(Commandes(app,autre,{shell.dossier}).executer(cmd)!!.sansTour && !GardeSimulee.restaure(autre))
                    suspendre("rm -f parchemins/*.verrou")
                }
                val sortie=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd)
                check(Histoire.leconId(j)!=id || j.etape!=k) {"bloqué $cle : $sortie"}
                when(cle) {
                    "cit6.0" -> {cadeau=sortie;check("rm -f bac_a_sable/" in cadeau && "leurre" !in cadeau)}
                    "cit6.1" -> check(sortie==cadeau.lines().filter{"rm" in it}.joinToString("\n"))
                    "cit6.2" -> {
                        check("-rw-r--r--" in taper("ls -l cadeau.sh") && lire("cadeau.sh")==cadeau)
                        for(i in 1..2) check(lire("bac_a_sable/tresor_$i.txt").isNotBlank())
                    }
                    "cit7.0" -> {
                        numero="Simulation • Termina\n$sortie"
                        check(sortie.lines().drop(1)==listOf("4242  miner_fictif","4249  flood_fictif"))
                    }
                    "cit7.1" -> {
                        check(GardeSimulee.calmes(j))
                        suspendre(cmd)
                        suspendre("citadelle ps")
                        check("_fictif" !in commandes.executer("citadelle ps")!!.texte)
                    }
                    "cit7.2" -> check(sortie.lines().size==3 && sortie.lines().all{it.startsWith("✔") && it.endsWith("  0")}) {sortie}
                    "cit8.0" -> {
                        val octets=lire("tresor/carte.txt").toByteArray()
                        val hash=java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(octets))
                        check(sortie=="$hash  tresor/carte.txt" && sortie in lire("empreintes_tresor.sha256"))
                    }
                    "cit8.1" -> check(sortie.lines().single{!it.endsWith(": OK")}.startsWith("tresor/couronne.txt: "))
                    "cit8.2" -> check(lire("altere.txt").trim()=="couronne")
                    "cit9.0" -> {
                        check(lire("coffre_de_secours.tar").lines().toSet()==objets.keys)
                        val noms=taper("ls parchemins").lines()
                        check(noms.size==4 && noms.all{it.endsWith(".verrou")})
                        check(!shell.existe(objets.keys.first()))
                    }
                    "cit9.1" -> {
                        check(taper("ls parchemins").lines().size==8)
                        for((rel,texte) in objets) check(lire(rel)==texte)
                    }
                    "cit9.2" -> check(taper("ls parchemins").lines().toSet()==objets.keys.map{it.substringAfter('/')}.toSet())
                    "cit9.3" -> check(sortie.lines().size==4 && sortie.lines().all{it.endsWith(": OK")})
                    "fo0.1" -> check("enclume.txt" in sortie && "cabane.sh" !in sortie)
                    "fo0.2" -> check(sortie.isNotBlank())
                    "fo1.0","fo2.0","fo3.0" -> check(sortie.isNotBlank())
                    "fo1.1" -> {contenu="#!/bin/sh\n"; check(shell.existe("cabane.sh"))}
                    "fo1.2" -> contenu+="mkdir -p cabane\n"
                    "fo1.3" -> contenu+="touch cabane/porte.txt cabane/toit.txt\n"
                    "fo1.4" -> check(sortie==contenu)
                    "fo1.5" -> {
                        check(taper("ls cabane").lines()==listOf("porte.txt","toit.txt"))
                        check(lire("cabane/porte.txt")=="")
                        val r=Recompenses.etat(j)
                        check(r.getJSONObject("exploits").has("forge.premier_coup"))
                        faveur=r.getJSONArray("faveurs").toString()
                        suspendre(cmd)
                    }
                    "fo2.1" -> check(sortie=="Bonjour Pixel")
                    "fo2.2" -> check("\$1" in lire("salut.sh"))
                    "fo2.3" -> check(sortie=="Bonjour Léa !")
                    "fo2.4" -> check(lire("salut.sh").trimEnd().lines().size==2)
                    "fo2.5" -> check(sortie=="Bonjour Léa !\nTu as donné 3 prénoms.")
                    "fo2.6" -> check(lire("question.sh").startsWith("read prenom\n"))
                    "fo2.7" -> check(sortie=="Salut Léa !")
                    "fo3.1" -> check(sortie.lines().last()=="2")
                    "fo3.2" -> check(Forge.dansCarnet(j,"code"))
                    "fo3.3" -> check(sortie=="La porte est là !")
                    "fo3.4" -> check(sortie=="Tour 1\nTour 2\nTour 3")
                    "fo3.5" -> {
                        check(taper("ls village").lines().toSet()==(1..10).map{"cabane_$it"}.toSet())
                        check("village" in taper("ls").lines())
                    }
                    "fo3.6" -> check(sortie=="10")
                    "fo3.7" -> check(sortie=="3\n2\n1")
                    "fo3.8" -> check(Forge.dansCarnet(j,"tours"))
                }
                if(id=="fo1" && k in 1..3) check(ForgeSimulee.documents(j)["forge/cabane.sh"]==contenu)
                val docs=DocumentsJeu.documents(j)
                verifierReprise()
                check(docs==DocumentsJeu.documents(j)) {cle}
                check(leurre.readText()=="leurre inerte" && verrou.readText()=="témoin" && copie.readText()=="leurre")
                check(recette.readText()=="faux script" && !File(forge,"cabane").exists() && !File(forge,"village").exists())
                check(!File(cit,"altere.txt").exists() && !File(forge,"salut.sh").exists())
                if(interne) println("OK P17 $langue $cle "+e.cmd)
            }
            acquis(id)
        }
        check(Histoire.leconId(j)=="fo4" && !Histoire.fini(j,"forge"))
        val gains=Recompenses.etat(j).getJSONObject("exploits")
        check(gains.has("forge.sans_indice") && gains.has("forge.premier_coup"))
        val xp=j.xp
        repeat(2) {
            suspendre("sh cabane.sh")
            suspendre("forge tours 1")
            Forge.leconFinie(j,"fo1")
            verifierReprise()
            check(j.xp==xp && Recompenses.etat(j).getJSONArray("faveurs").toString()==faveur)
        }
        println("OK P1.7 $langue : ${controles-initial} refus, 9 annulations, 3 retours, 39 reprises, récompenses uniques")
    }
    citadelleEtForge()
    fun finForge() {
        val initial=controles
        val forge=File(j.terrain,"forge")
        val leurre=File(forge,"donjon.sh").apply {writeText("leurre")}
        val plan=Recettes.apercu(j)
        val lieu=if(langue=="fr") "La grotte de Pixel" else "Pixel Cave"
        val photo=Forge.photoOctets()
        check(photo.size==1669 && Forge.aExif(photo))
        for (cmd in listOf("doom","sh serpent.py","python3 serpent.py","sh mon_jeu/devinette.sh","sh ../donjon.sh",
            "echo x > site/index.html","forge carte \"../test\"","forge carte \"abc; id\"","curl localhost:8643",
            "curl localhost:8642/","curl https://example.invalid","forge exif ../photo_exemple.jpg",
            "forge nettoie /sdcard/photo_exemple.jpg","forge appareil A/B","forge serveur start","forge publier site",
            "forge erreur index.error","forge bilan extra")) bloquer(cmd)
        println("OK refus fo4 $langue doom")
        suspendre("forge serveur")
        suspendre("forge publier")
        suspendre("forge bilan")
        var html=""
        var css=""
        var annulations=0
        for(id in listOf("fo4","fo5","fo6","fo7")) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                val cmd=when(cle) {
                    "fo4.2" -> "forge erreur IndexError"
                    "fo5.6" -> "forge carte \"$lieu\""
                    "fo7.3" -> "forge appareil Terminacam"
                    else -> e.cmd
                }
                val interne=Commandes.modeleForge(cmd)
                if(interne) {
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    val avant=ForgeSimulee.documents(j)
                    annuler(cmd)
                    annulations++
                    check(avant==ForgeSimulee.documents(j))
                }
                when(cle) {
                    "fo4.2" -> {suspendre(e.cmd);suspendre("forge erreur");suspendre("forge erreur NameError")}
                    "fo5.4","fo6.2","fo6.6","fo6.7","fo7.5" -> {
                        val autre=Jeu(app)
                        val module=autre.module("forgeSimulee")
                        when(cle) {
                            "fo5.4" -> module.put("donjon.sh","leurre")
                            "fo6.2" -> module.put("site/index.html","leurre")
                            "fo6.6" -> module.put("site/style.css","leurre")
                            "fo6.7" -> module.put("serveur","stop")
                            else -> autre.module("forgeMedia").put("photo","exemple")
                        }
                        val avant=autre.extra.toString()
                        check(Commandes(app,autre,{shell.dossier}).executer(cmd)!!.sansTour)
                        check(avant==autre.extra.toString())
                    }
                    "fo6.0" -> suspendre("curl localhost:8642")
                    "fo6.9" -> suspendre("curl localhost:8642")
                    "fo7.3" -> {suspendre(e.cmd);suspendre("forge appareil");suspendre("forge appareil Pixel")}
                }
                val texte=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd).trimEnd()
                val docs=ForgeSimulee.documents(j)
                fun lire(nom:String)=docs.getValue("forge/$nom")!!
                when(cle) {
                    "fo4.0" -> check("IndexError" in texte && "Traceback" in texte)
                    "fo4.1" -> check(texte==Forge.serpentPy().trimEnd() && "sys.argv[1]" in texte)
                    "fo4.2" -> check("[erreur] IndexError (ok)" in ForgeSimulee.carnet(j))
                    "fo4.3" -> check(texte==plan && "♥" in texte && "X" in texte)
                    "fo5.1" -> check(texte==Forge.devinetteSh().trimEnd() && "read reponse" in texte)
                    "fo5.2" -> {
                        val n=j.module("forgeSimulee").getInt("essais")
                        check(n in 1..10 && texte.lines().size==n+1)
                        for(i in 1 until n) check(texte.lines()[i]=="$i → "+t("fo.devinette.plus"))
                        check(texte.endsWith("$n → "+t("fo.devinette.bravo","n" to n)))
                    }
                    "fo5.3" -> check(lire("donjon.sh")==cmd.split('\'')[1]+"\n" && !Forge.donjonOk(j))
                    "fo5.4" -> check(Forge.donjonOk(j) && (1..3).all { "forge/mon_jeu/donjon/salle_$it" in ForgeSimulee.arbre(j) })
                    "fo5.5" -> check(lire("mon_jeu/donjon/salle_3/tresor.txt")=="Le trésor est ici !\n")
                    "fo5.6" -> {
                        check(lire("mon_jeu/.lieu")=="$lieu\n")
                        check(Maison.noeuds(j).any { it.genre=="jeu" && lieu in it.etiquette }) { "carte $lieu" }
                    }
                    "fo5.7" -> check(texte.lines().size==8 && "mon_jeu/.lieu" in texte && "salle_3/tresor.txt" in texte)
                    "fo6.1","fo6.2","fo6.4" -> {html+=cmd.split('\'')[1]+"\n";check(lire("site/index.html")==html)}
                    "fo6.3" -> {css=cmd.split('\'')[1]+"\n";check(lire("site/style.css")==css)}
                    "fo6.5","fo6.7" -> check(texte==html.trimEnd() && lire("site/style.css")==css)
                    "fo6.6" -> check(Forge.serveurOk(j) && !Forge.arreteOk(j))
                    "fo6.8" -> check(!Forge.serveurOk(j) && Forge.arreteOk(j))
                    "fo6.9" -> check((if(langue=="fr") "Rien" else "Nothing") in texte)
                    "fo7.0" -> check(ForgeMedia.photo(j)!!.contentEquals(photo))
                    "fo7.1" -> check("photo_exemple.jpg" in texte)
                    "fo7.2" -> check("Terminacam" in texte && "TC-7" in texte && "2026" in texte)
                    "fo7.3" -> check("[appareil] Terminacam (ok)" in ForgeSimulee.carnet(j))
                    "fo7.4" -> {
                        val propre=ForgeMedia.photo(j)!!
                        check(propre.size==1309 && propre.contentEquals(Forge.sansExif(photo)))
                        check(Forge.exifDe(propre)!!.isEmpty() && Forge.photoPropre(j) && Forge.photoOctets().contentEquals(photo))
                    }
                    "fo7.5" -> {
                        val certificat=lire("certificat_de_la_forge.txt")
                        check(listOf(lieu,"Bienvenue chez Pixel","Pixou").all{it in certificat} && "127.0.0.1" !in certificat) {certificat}
                        check(Forge.manquesBilan(j).isEmpty())
                    }
                }
                verifierReprise()
                check(docs==ForgeSimulee.documents(j) && Phare.actifs().isEmpty())
                check(leurre.readText()=="leurre" && listOf("mon_jeu","site","multimedia","serpent.py","certificat_de_la_forge.txt").none{File(forge,it).exists()})
                if(interne) println("OK P18 $langue $cle "+e.cmd)
            }
            acquis(id)
        }
        val xp=j.xp
        check(annulations==24)
        repeat(2) {
            commandes.executer("aile forge")
            suspendre("forge bilan")
            verifierReprise()
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.fini(j,"forge") && Histoire.ailes(j).count{it=="forge"}==1 && j.xp==xp)
            check(Quetes.liste(q,"objets").count{it=="marteau_de_forge"}==1 && Quetes.liste(q,"titres").count{it=="maitre_de_la_forge"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="forge" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.8 $langue : "+(controles-initial)+" refus, $annulations annulations, 28 reprises, récompense unique")
    }
    finForge()
    fun parcoursRobots() {
        val initial=controles
        val lectures=setOf("at0.0","at0.1","at0.2","at1.0","at1.1","at1.5","at4.1")
        val anciennes=listOf("lampe on","vibre 300","batterie")
        val actions=listOf("atelier lampe","atelier vibration","atelier batterie")
        val dossier=File(j.terrain,"robots")
        fun virtuel() {
            check(listOf("robot","cerveau.sh","cerveau_exemple.sh",Atelier.CARNET,"plan_de_l_atelier.txt")
                .none { File(dossier,it).exists() }) {"fichier physique dans robots"}
        }
        fun robot()=Atelier.robot(j).let { Triple(it.x,it.y,it.d) }
        fun etatRobot()=listOf(robot(),Atelier.capteur(j),Atelier.cleArene(j),
            RobotsSimules.documents(j),Atelier.carnet(j),Atelier.etat(j).optInt("journal"),
            Atelier.etat(j).optBoolean("lampe"),Atelier.etat(j).optInt("vibration"),Atelier.etat(j).optInt("batterie"))
        fun erreur(cmd:String) {
            val avant=etatRobot()
            suspendre(cmd)
            check(avant==etatRobot()) {"état robot modifié par $cmd"}
        }
        aile("robots")
        virtuel()
        val graine=Atelier.graine(j)
        val porte=Atelier.porte(graine)
        val cartes=Atelier.choixCartes(graine)
        val (v,ms,cm)=Atelier.reflexe(graine)
        check(porte in setOf("et","ou") && cartes.size==3 && cm==v*ms/1000)
        val verrou=etatRobot()
        fun verrouTelephone(cmd:String) {
            check(!Shell.exercice(cmd))
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.startsWith("🔒") && !j.extra.has("tourSimulee"))
            controles++
        }
        (anciennes+"lampe off").forEach(::verrouTelephone)
        for(cmd in listOf("vibre 1","sh cerveau.sh","sh robot/moteur",
            "edite /sdcard/cerveau.sh","edite ../cerveau.sh","echo 1 > /sys/class/leds",
            "echo 1 > ../robot/led","echo 1 >> robot/led","echo 2 > robot/led",
            "echo avance > /dev/ttyUSB0","cp ../cerveau_exemple.sh cerveau.sh",
            "atelier pas; id","atelier robot https://example.invalid","atelier vibration 300",
            "atelier batterie /proc/version","atelier lampe on","atelier ou 1 2; sh")) bloquer(cmd)
        erreur("atelier pas")
        check(verrou==etatRobot())
        var annulations=0
        var reprises=0
        for(id in (0..7).map{"at$it"}) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                val cmd=when(cle) {
                    "at2.3" -> "atelier ou 2 1"
                    "at2.6" -> "atelier cases 3"
                    "at3.4" -> "atelier verite "+if(porte=="et") "0 0 0 1" else "0 1 1 1"
                    "at3.6" -> "atelier choix "+cartes.joinToString(" ") {if(langue=="fr") it.third else t("at.mot."+it.third).lowercase()}
                    "at4.5" -> "edite cerveau.sh droite avance"
                    "at7.2" -> "atelier reflexe $cm"
                    else -> e.cmd
                }
                val interne=cle !in lectures
                if(interne) {
                    val avant=etatRobot()
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    annuler(cmd)
                    annulations++
                    check(avant==etatRobot()) {"annulation $cle"}
                }
                when(cle) {
                    "at1.2" -> erreur("echo 0 > robot/led")
                    "at2.3" -> {erreur(e.cmd);erreur("atelier ou 1 1")}
                    "at2.6" -> {erreur(e.cmd);erreur("atelier cases 4")}
                    "at3.4" -> {erreur(e.cmd);erreur("atelier verite 1 0 1 0")}
                    "at3.6" -> {
                        erreur(e.cmd)
                        erreur("atelier choix "+cartes.joinToString(" ") {if(it.third=="et") "ou" else "et"})
                    }
                    "at5.0" -> {
                        // Quatre copies en mémoire, sans écrire le profil ni attribuer de gains.
                        val fins=listOf(Triple(7,4,"E"),Triple(5,0,"E"),Triple(1,0,"E"),Triple(5,5,"O"))
                        val tailles=listOf(17,16,18,18)
                        for (i in fins.indices) {
                            val copie=Jeu(app)
                            val h=Histoire.h(copie)
                            check((1..256).any { n ->
                                h.put("born",n)
                                Atelier.areneDefi(Atelier.graine(copie))==i
                            })
                            val terminal=Commandes(app,copie,{shell.dossier})
                            check(!terminal.executer(cmd)!!.sansTour)
                            copie.etape=1
                            val boucle=Histoire.etapes(copie,"at5")[1].cmd
                            val c=Atelier.etat(copie)
                            c.put("programme","inconnu")
                            check(terminal.executer(boucle)!!.sansTour && c.getJSONObject("defi").getInt("pas")==0)
                            c.put("programme","condition")
                            check(!terminal.executer(boucle)!!.sansTour)
                            val r=Atelier.robot(copie)
                            val d=c.getJSONObject("defi")
                            check(Triple(r.x,r.y,r.d)==fins[i] && d.getJSONArray("vus").length()==tailles[i])
                            check(d.getInt("chocs")==0 && d.getInt("pas")==20 && d.getBoolean("fini"))
                            check(terminal.executer(boucle)!!.sansTour && d.getInt("pas")==20)
                        }
                        println("OK quatre arènes $langue · 17/16/18/18 cases, zéro choc et rejeu bloqué")
                    }
                    "at4.5" -> {erreur("edite cerveau.sh");erreur("edite cerveau.sh avance droite")}
                    "at7.2" -> {erreur(e.cmd);erreur("atelier reflexe ${cm+1}")}
                    "at7.4","at7.5","at7.6" -> { check(cmd==actions[k-4]);verrouTelephone(anciennes[k-4]) }
                }
                val texte=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd).trimEnd()
                val docs=RobotsSimules.documents(j)
                fun lire(rel:String)=docs.getValue("robots/$rel")!!
                check(texte.isNotBlank() || cle=="at0.0") {"réponse vide $cle"}
                check(Atelier.lireRobot(j,"capteur_distance")?.trim()==Atelier.capteur(j).toString()) {cle}
                when(cle) {
                    "at0.1" -> check("plan_de_l_atelier.txt" in texte && "robot" in texte)
                    "at0.2" -> check(texte==lire("plan_de_l_atelier.txt").trimEnd())
                    "at1.0" -> check(listOf("led","capteur_distance","moteur").all {it in texte})
                    "at1.1" -> check(texte=="0")
                    "at1.2" -> check(lire("robot/led").trim()=="1")
                    "at1.3" -> check(Atelier.dansCarnet(j,"led","1"))
                    "at1.4" -> check(lire("robot/led").trim()=="0")
                    "at1.5" -> check(texte=="60")
                    "at2.0" -> check(robot()==Triple(1,1,"E"))
                    "at2.1" -> check(lire("robot/moteur").trim()=="avance" && robot()==Triple(1,1,"E"))
                    "at2.2" -> check(robot()==Triple(2,1,"E") && Atelier.capteur(j)==50)
                    "at2.3" -> check(Atelier.dansCarnet(j,"ou"))
                    "at2.4" -> check(lire("robot/moteur").trim()=="droite" && robot()==Triple(2,1,"E"))
                    "at2.5" -> check(robot()==Triple(2,1,"S") && Atelier.capteur(j)==30)
                    "at2.6" -> check(Atelier.dansCarnet(j,"cases"))
                    "at3.1" -> check(texte=="vrai")
                    "at3.2" -> check(texte=="libre")
                    "at3.3" -> check(t("at.mot.$porte").uppercase() in texte.uppercase())
                    "at3.4" -> check(Atelier.dansCarnet(j,"verite"))
                    "at3.5" -> check(cartes.all {t("at.choix.${it.second}") in texte})
                    "at3.6" -> check(Atelier.dansCarnet(j,"choix"))
                    "at4.0" -> check(texte.lines()==List(3){"30"})
                    "at4.1" -> check(texte==Atelier.cerveauExemple().trimEnd())
                    "at4.2" -> check(lire("cerveau.sh")==lire("cerveau_exemple.sh"))
                    "at4.3" -> check(robot()==Triple(1,1,"E") && Atelier.capteur(j)==60)
                    "at4.4" -> {
                        check(Atelier.pasDepuis(j,"essai_debut")==10 && robot()==Triple(7,1,"E"))
                        check(Atelier.capteur(j)==0 && Atelier.carnet(j).lines().count {it.endsWith("(choc)")}==4)
                    }
                    "at4.5" -> check(Atelier.cerveauMalinOk(lire("cerveau.sh")) && "droite" in lire("cerveau.sh"))
                    "at5.0" -> {
                        val arene=Atelier.areneDefi(graine).toString()
                        val depart=Atelier.depart(arene)
                        check(Atelier.cleArene(j)==arene && robot()==Triple(depart.x,depart.y,depart.d))
                    }
                    "at5.1" -> {
                        val defi=Atelier.etat(j).getJSONObject("defi")
                        check(defi.getBoolean("fini") && defi.getInt("pas")==20 && defi.getInt("chocs")==0)
                        check(defi.getJSONArray("vus").length()>=12 && Atelier.dansCarnet(j,"defi"))
                        check(Recompenses.etat(j).getJSONObject("exploits").has("atelier.robot"))
                    }
                    "at6.3" -> {
                        val journal=lire("robot/journal.txt").trimEnd().lines()
                        check(journal.size==32 && texte.lines()==journal.takeLast(5))
                    }
                    "at7.1" -> check("$v" in texte && "$ms" in texte)
                    "at7.2" -> check(Atelier.dansCarnet(j,"reflexe"))
                    "at7.4" -> check(Atelier.etat(j).getBoolean("lampe"))
                    "at7.5" -> check(Atelier.etat(j).getInt("vibration")==300)
                    "at7.6" -> check(Atelier.etat(j).getInt("batterie")==75)
                }
                val avant=etatRobot()
                verifierReprise()
                reprises++
                check(avant==etatRobot() && essais.get()==0) {"reprise $cle"}
                virtuel()
                if(interne) println("OK P19 $langue $cle "+e.cmd)
            }
            acquis(id)
        }
        check(annulations==36 && reprises==43)
        val xp=j.xp
        val finalRobot=etatRobot()
        repeat(2) {
            commandes.executer("aile robots")
            erreur("atelier pas")
            erreur("atelier batterie")
            verifierReprise()
            check(j.xp==xp && etatRobot()==finalRobot && Histoire.fini(j,"robots"))
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it=="robots"}==1)
            check(Quetes.liste(q,"objets").count{it=="robot_miniature"}==1 && Quetes.liste(q,"titres").count{it=="roboticien"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="robots" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.9 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, récompense unique")
    }
    parcoursRobots()
    fun parcoursOndes() {
        val initial=controles
        val lectures=setOf("on0.0","on0.1","on0.2","on10.2")
        val dossier=File(j.terrain,"ondes")
        val gr=Histoire.graine(j)
        val regle=Ondes.regleReponse(gr)
        val libre=Ondes.libreCartes(gr)
        val choix=Ondes.choixCartes(gr)
        val distance=Ondes.valleeM(gr)
        val sf=Ondes.sfMin(distance)!!
        val messages=Ondes.messagesHeure(sf)
        val cible=Ondes.defiCible(gr)
        val sos="mesh-envoie $cible \"SOS\""
        val direct=Ondes.envoi("feu")
        val detour=Ondes.envoi("feu",listOf("roche"))
        check(direct.ok && "roche" in direct.chemin && detour.ok && "roche" !in detour.chemin)
        check(Ondes.porteeM(sf)>=distance && Ondes.facteurs().filter{it<sf}.all{Ondes.porteeM(it)<distance})
        check(messages==36_000_000L/Ondes.tempsEmissionUs(sf))
        fun tempete(dest:String,coupes:List<String>):List<String>? {
            val trajet=Ondes.envoi(dest,coupes)
            if(!trajet.ok) return null
            if(coupes.size==3) return coupes
            for(relais in trajet.chemin.drop(1).dropLast(1)) {
                tempete(dest,coupes+relais)?.let {return it}
            }
            return null
        }
        val sol=tempete(cible,emptyList()) ?: error("aucun détour vers $cible")
        check(sol.distinct().size==3 && Ondes.coupesDefi()==3)
        // Quatre copies du même point de départ. Sans Tour ni sauvegarde, on isole
        // le traitement des commandes. La partie principale vérifie la progression.
        fun variantesDefi() {
            val fichier=Parties.fichierActif(app).readBytes()
            for(dest in listOf("ombre","machine","feu","poison")) {
                val autre=Jeu(app)
                val h=Histoire.h(autre)
                check((1L..512L).any {h.put("born",it); Ondes.defiCible(Histoire.graine(autre))==dest})
                val commandesCopie=Commandes(app,autre,{shell.dossier})
                fun jouer(cmd:String) {
                    val rep=commandesCopie.executer(cmd) ?: error(cmd)
                    check(!rep.sansTour && rep.code==0) {"$dest $cmd ${rep.texte}"}
                }
                fun refuser(cmd:String) {
                    val avant=Ondes.etat(autre).toString()
                    check(commandesCopie.executer(cmd)!!.sansTour && Ondes.etat(autre).toString()==avant) {"$dest $cmd"}
                }
                jouer("ondes defi")
                check(Ondes.etat(autre).getString("cible")==dest && Ondes.coupes(autre).isEmpty())
                autre.etape=1
                val suite=tempete(dest,emptyList()) ?: error(dest)
                for((i,relais) in suite.withIndex()) {
                    val chemin=Ondes.envoi(dest,Ondes.coupes(autre)).chemin
                    val hors=Ondes.noeuds().first{it !in chemin && it !in Ondes.coupes(autre)}
                    for(invalide in listOf("camp","racine",dest,hors)) refuser("mesh-coupe $invalide")
                    jouer("mesh-coupe $relais")
                    check(Ondes.coupes(autre)==suite.take(i+1) && Ondes.defiCoupes(autre)==i+1)
                }
                autre.etape=2
                val fausse=if(dest=="feu") "ombre" else "feu"
                refuser("mesh-envoie $fausse \"SOS\"")
                jouer("mesh-envoie $dest \"SOS\"")
                check(Ondes.dansCarnet(autre,"defi") && "SOS" !in Ondes.carnet(autre))
                check(Parties.fichierActif(app).readBytes().contentEquals(fichier))
            }
            println("OK copies ondes $langue : 4 cibles, 12 coupures, refus camp, racine, hors trajet et mauvaise destination")
        }
        var annulations=0
        var reprises=0
        var retablies=0
        fun docs()=DocumentsJeu.documents(j).filterKeys{it.startsWith("ondes/")}
        fun bilan()=listOf(docs(),Ondes.carnet(j),Ondes.coupes(j),Ondes.etat(j).optInt("sf"),
            Ondes.etat(j).optString("cible"),Ondes.defiCoupes(j),Port.eteints(j).toList())
        fun erreur(cmd:String) {
            val avant=bilan()
            suspendre(cmd)
            check(avant==bilan()) {"erreur non neutre $cmd"}
        }
        fun reprise(cle:String) {
            val avant=bilan()
            verifierReprise()
            reprises++
            check(bilan()==avant && essais.get()==0 && Phare.actifs().isEmpty()) {"reprise $cle"}
            check(listOf(Ondes.CARNET,"plan_de_la_tour.txt","capteurs_exemple.json")
                .none {File(dossier,it).exists()}) {"fichier physique $cle"}
            check("bonjour" !in Ondes.carnet(j) && "SOS" !in Ondes.carnet(j))
        }
        fun verifierCommande(cmd:String) {
            val avant=bilan()
            for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
            annuler(cmd)
            annulations++
            check(avant==bilan()) {"annulation $cmd"}
        }
        aile("ondes")
        val port=Port.eteints(j).toList()
        val verrou=bilan()
        for(cmd in listOf("nmcli device wifi list","rfkill list","bluetoothctl scan on","rtl_433 -F json",
            "dump1090","meshtastic --info","ondes canaux /proc/net/wireless","ondes onde https://example.invalid",
            "mesh-route 192.0.2.1","mesh-coupe ../roche","mesh-envoie feu \"test\"","mesh-envoie feu SOS",
            "mesh-envoie https://example.invalid \"SOS\"","mesh-envoie feu \"SOS\"; id",
            "echo \$((300000000 / 0))","grep -o '\"temperature_C\": [-0-9.]*' /sdcard/capteurs_exemple.json")) bloquer(cmd)
        erreur("ondes defi")
        check(bilan()==verrou)
        for(id in (0..10).map{"on$it"}) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(cle=="on8.1") {
                    erreur("mesh-coupe camp")
                    erreur("mesh-coupe racine")
                    erreur("mesh-coupe $cible")
                    erreur(sos)
                    for((i,relais) in sol.withIndex()) {
                        check(j.etape==1 && Ondes.coupes(j)==sol.take(i))
                        check(relais in Ondes.route("camp",cible,Ondes.coupes(j))!!.drop(1).dropLast(1))
                        val cmd="mesh-coupe $relais"
                        verifierCommande(cmd)
                        val texte=corps(sim(cmd,e.cmd))
                        val chemin=Ondes.route("camp",cible,Ondes.coupes(j))!!
                        check(Ondes.coupes(j)==sol.take(i+1) && Ondes.defiCoupes(j)==i+1)
                        check(relais !in chemin && Ondes.ligneChemin(chemin).trim() in texte)
                        reprise("$cle/$i")
                        if(i<2) {
                            check(j.etape==1 && !Ondes.dansCarnet(j,"defi"))
                            erreur(cmd)
                            erreur(sos)
                        }
                    }
                    check(j.etape==2 && Histoire.leconId(j)==id)
                    println("OK P110 $langue $cle "+e.cmd)
                    retablies++
                    continue
                }
                val cmd=when(cle) {
                    "on1.3" -> if(langue=="fr") "ondes longueur 34,6 cm" else "ondes longueur 0.346 m"
                    "on1.5" -> "ondes traverse lora"
                    "on4.2" -> "ondes regle "+regle.joinToString(" ")
                    "on4.4" -> "ondes libre "+libre.joinToString(" "){it.third}
                    "on5.4" -> "ondes vallee $sf"
                    "on5.6" -> "ondes messages $messages"
                    "on6.3" -> "ondes choix "+choix.joinToString(" "){it.third}
                    "on8.2" -> sos
                    else -> e.cmd
                }
                val interne=cle !in lectures
                if(interne) verifierCommande(cmd)
                when(cle) {
                    "on1.3" -> {erreur(e.cmd);erreur("ondes longueur 12")}
                    "on1.5" -> {erreur(e.cmd);erreur("ondes traverse wifi5")}
                    "on4.2" -> {erreur(e.cmd);erreur("ondes regle "+regle.reversed().joinToString(" "))}
                    "on4.4" -> {erreur(e.cmd);erreur("ondes libre "+libre.joinToString(" "){if(it.third=="l") "r" else "l"})}
                    "on5.4" -> {erreur(e.cmd);erreur("ondes vallee "+Ondes.facteurs().first{it!=sf})}
                    "on5.6" -> {erreur(e.cmd);erreur("ondes messages ${messages+2}")}
                    "on6.3" -> {erreur(e.cmd);erreur("ondes choix "+choix.joinToString(" "){if(it.third=="p") "m" else "p"})}
                    "on7.1" -> erreur("mesh-coupe roche")
                    "on8.0" -> variantesDefi()
                    "on8.2" -> erreur("mesh-envoie "+Ondes.noeuds().first {it !in setOf(cible,"camp")}+" \"SOS\"")
                }
                val texte=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd).trimEnd()
                check(texte.isNotBlank() || cle=="on0.0") {"réponse vide $cle"}
                when(cle) {
                    "on0.1" -> check("plan_de_la_tour.txt" in texte && Ondes.CARNET in texte)
                    "on0.2" -> check(texte==docs().getValue("ondes/plan_de_la_tour.txt")!!.trimEnd())
                    "on1.0" -> check("2 400 000 000" in texte && Ondes.dansCarnet(j,"onde"))
                    "on1.1" -> check("868 000 000" in texte && t("on.tech.lora") in texte)
                    "on1.2" -> check(texte=="125")
                    "on1.3" -> check(Ondes.dansCarnet(j,"longueur"))
                    "on1.4" -> check(listOf("lora","wifi24","wifi5").all {t("on.tech.$it") in texte})
                    "on1.5" -> check(Ondes.dansCarnet(j,"traverse") && Ondes.traverseLeMieux()=="lora")
                    "on2.0" -> check(t("on.canaux.exemple") in texte &&
                        t("on.canaux.bandes","n" to 14,"b24" to 10,"b5" to 4,"b6" to 0) in texte)
                    "on2.1" -> check(Ondes.dansCarnet(j,"voisins"))
                    "on3.0" -> check(Ondes.dansCarnet(j,"radios") && OndesSimulees.confidentialite() in texte && "/sys" !in texte)
                    "on4.0" -> check("10M" in texte && "10G" in texte)
                    "on4.1" -> check(Ondes.regleCartes(gr).all{t("on.tech.${it.second}") in texte})
                    "on4.2" -> check(Ondes.dansCarnet(j,"regle"))
                    "on4.3" -> check(libre.all{t("on.tech.${it.second}") in texte})
                    "on4.4" -> check(Ondes.dansCarnet(j,"libre"))
                    "on5.0" -> check(Ondes.dansCarnet(j,"lora"))
                    "on5.1" -> check(texte=="32768")
                    "on5.2" -> check("32.768 ms" in texte && "1.024 ms" in texte)
                    "on5.3" -> check(Ondes.facteurs().all{"SF$it " in texte})
                    "on5.4" -> check(Ondes.etat(j).getInt("sf")==sf && Ondes.dansCarnet(j,"vallee"))
                    "on5.5" -> check(texte=="36")
                    "on5.6" -> check("$messages" in texte && Ondes.dansCarnet(j,"messages"))
                    "on6.0" -> check(Ondes.dansCarnet(j,"passerelle"))
                    "on6.1" -> check(Ondes.dansCarnet(j,"maillage"))
                    "on6.2" -> check(choix.all{t("on.choix.${it.second}") in texte})
                    "on6.3" -> check(Ondes.dansCarnet(j,"choix"))
                    "on7.0" -> check(Ondes.noeuds().filter{it!="camp"}.all{it in texte})
                    "on7.1" -> check(Ondes.ligneChemin(direct.chemin).trim() in texte && Ondes.dansCarnet(j,"envoie"))
                    "on7.2" -> check(Ondes.coupes(j)==listOf("roche"))
                    "on7.3" -> check(Ondes.ligneChemin(detour.chemin).trim() in texte && Ondes.dansCarnet(j,"detour"))
                    "on7.4" -> check(Ondes.ligneChemin(detour.chemin).trim() in texte)
                    "on7.5" -> check(Ondes.coupes(j).isEmpty() && Ondes.dansCarnet(j,"rallume"))
                    "on8.0" -> check(Ondes.etat(j).getString("cible")==cible && Ondes.defiCoupes(j)==0 && cible in texte)
                    "on8.2" -> {
                        check("SOS" in texte && Ondes.ligneChemin(Ondes.envoi(cible,sol).chemin).trim() in texte)
                        check(Ondes.dansCarnet(j,"defi") && Recompenses.etat(j).getJSONObject("exploits").has("ondes.onde"))
                    }
                    "on9.0" -> check(Ondes.dansCarnet(j,"adulte"))
                    "on9.1" -> check(Ondes.dansCarnet(j,"noeud"))
                    "on10.0" -> check(Ondes.dansCarnet(j,"ecoute"))
                    "on10.1" -> check(listOf("830","420","870").all{it in texte})
                    "on10.2" -> check(texte==Ondes.capteursTexte().trimEnd() && texte.lines().size==4)
                    "on10.3" -> check(texte.lines()==listOf("7.4","19.8","7.6").map{"\"temperature_C\": $it"})
                    "on10.4" -> check(Ondes.dansCarnet(j,"anonyme"))
                }
                reprise(cle)
                check(Port.eteints(j).toList()==port)
                if(interne) {
                    retablies++
                    println("OK P110 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
        }
        check(retablies==40 && annulations==42 && reprises==46)
        val xp=j.xp
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile ondes")
            erreur(sos)
            erreur("ondes defi")
            verifierReprise()
            check(j.xp==xp && bilan()==fin && Histoire.fini(j,"ondes"))
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it=="ondes"}==1)
            check(Quetes.liste(q,"objets").count{it=="antenne_miniature"}==1 && Quetes.liste(q,"titres").count{it=="maitre_des_ondes"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="ondes" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.10 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, récompense unique")
    }
    parcoursOndes()
    fun parcoursObservatoire() {
        val initial=controles
        val lectures=setOf("ob0.0","ob0.1","ob0.2","ob1.1","ob1.5","ob4.2","ob5.4","ob9.6")
        val gr=Histoire.graine(j)
        val exemple=t("ob.mission.exemple")
        val source=Observatoire.texteTypes().trimEnd().lines()
        val oubli=source.sorted()[Observatoire.oubli(gr,source.size)]
        val manquant=oubli.substringBefore(' ')
        val mot=if(langue=="fr") "le" else "the"
        val questions=Observatoire.questions(gr)
        val decoupe=Observatoire.decoupeReponse(gr)
        val consignes=Observatoire.consigneCartes(gr)
        val biais=Observatoire.biaisCartes(gr)
        val reponses=mapOf(
            "ob1.3" to "echo \"$exemple\" > mission.txt",
            "ob2.5" to "observatoire oubli $manquant",
            "ob4.4" to "agent refuse "+Observatoire.dangereuse(gr),
            "ob5.6" to "observatoire piege "+t("ob.mot.famille"),
            "ob6.5" to "observatoire biais "+biais.first{it.rep=="o"}.n,
            "ob7.4" to "devine-mot suite $mot",
            "ob7.5" to "devine-mot phrase $mot",
            "ob7.6" to "observatoire perroquet "+Observatoire.perroquetCartes(gr).joinToString(" "){it.rep},
            "ob8.5" to "assistant fausses "+questions.filter{it.fausse}.joinToString(" "){"${it.n}"},
            "ob8.7" to "observatoire confier "+Observatoire.confierCartes(gr).joinToString(" "){it.rep},
            "ob8.9" to "observatoire nuances "+Observatoire.nuancesCartes(gr).joinToString(" "){it.rep},
            "ob9.1" to "observatoire decoupe "+decoupe.joinToString(" "),
            "ob9.2" to "observatoire consigne "+consignes.first{it.third=="true"}.first,
            "ob9.7" to "agent refuse "+Observatoire.dangereuse(gr,"equipe"))
        fun docs()=DocumentsJeu.documents(j).filterKeys{it.startsWith("observatoire/")}
        fun bilan()=listOf(docs(),Observatoire.carnet(j),Observatoire.copiesFaites(j),
            Observatoire.etat(j).optBoolean("boucle_tel"),Observatoire.etat(j).optString("modele_de"),
            Observatoire.etat(j).optInt("phrases"),Observatoire.env600(j))
        fun erreur(cmd:String) {
            val avant=bilan()
            suspendre(cmd)
            check(avant==bilan()) {"erreur non neutre $cmd"}
        }
        fun verifierErreurs(cle:String,cmd:String) {
            when(cle) {
                "ob1.3" -> erreur("echo \"Compte creatures.txt\" > mission.txt")
                "ob2.5" -> erreur("observatoire oubli "+source.first{it!=oubli}.substringBefore(' '))
                "ob4.4","ob9.7" -> {
                    val groupe=if(cle=="ob4.4") "agent" else "equipe"
                    val sure=Observatoire.propositions(gr,groupe).first{it.sur}
                    erreur("agent refuse ${sure.n}")
                    bloquer("agent accepte "+Observatoire.dangereuse(gr,groupe))
                }
                "ob6.5" -> erreur("observatoire biais "+biais.first{it.rep!="o"}.n)
                "ob7.6","ob8.7","ob8.9" -> erreur(cmd.dropLast(1)+when(cmd.last()){
                    'v' -> 'f';'f' -> 'v';'c' -> 'g';else -> 'c'})
                "ob8.5" -> erreur("assistant fausses "+questions.filter{!it.fausse}.take(2).joinToString(" "){"${it.n}"})
                "ob9.1" -> erreur("observatoire decoupe "+decoupe.reversed().joinToString(" "))
                "ob9.2" -> erreur("observatoire consigne "+consignes.first{it.third!="true"}.first)
                "ob9.9","ob9.10" -> erreur("agent bilan")
            }
        }
        fun histogramme(valeurs:List<String>)=valeurs.groupingBy{it}.eachCount().entries
            .sortedWith(compareByDescending<Map.Entry<String,Int>>{it.value}.thenByDescending{it.key})
            .take(5).map{"${it.value} ${it.key}"}
        var copies=0
        var scoreVolcan=0
        fun effets(cle:String,texte:String) {
            val fichiers=docs()
            fun lire(rel:String)=fichiers["observatoire/$rel"] ?: error("absent $cle $rel")
            fun lignes(rel:String)=lire(rel).trimEnd().lines()
            fun note(nom:String)=check(Observatoire.dansCarnet(j,nom)) {"note $cle $nom"}
            fun differences(rel:String,apres:String) {
                val a=lignes(rel)
                val b=lignes(apres)
                check(a!=b && b==a.distinct().sorted())
                check(texte.lines().any{it.startsWith("-") && it.drop(1).trim() in a}) {texte}
            }
            when(cle) {
                "ob0.1" -> check("coupole.txt" in texte && "missions" in texte)
                "ob0.2" -> check(texte==lire("coupole.txt").trimEnd())
                "ob1.0" -> check(exemple in texte)
                "ob1.1" -> check(texte==t("ob.mission.floue"))
                "ob1.2" -> check(t("ob.assistant.pas_compris") in texte && !Observatoire.rapportOk(j))
                "ob1.3" -> check(lire("missions/mission.txt").trim()==exemple && Observatoire.missionOk(j))
                "ob1.4","ob1.5" -> {
                    val attendu=t("ob.assistant.compte","fichier" to "creatures.txt","n" to 10,"filtre" to t("ob.type.feu"))
                    check(Observatoire.rapportOk(j) && lire("missions/rapport.txt").trim()==attendu)
                    if(cle=="ob1.5") check(texte==attendu)
                }
                "ob2.0" -> check(lire("missions/test.sh")==Observatoire.testSh())
                "ob2.1" -> check(lignes("missions/tri.txt")==source.sorted()-oubli && !Observatoire.triOk(j))
                "ob2.2" -> check(texte=="20 creatures.txt\n19 tri.txt\n39 total")
                "ob2.3" -> check(texte.lines().any{it.startsWith("-") && it.drop(1).trim()==oubli}) {texte}
                "ob2.4" -> check(!Observatoire.triOk(j))
                "ob2.5" -> note("oubli")
                "ob2.6" -> check(Observatoire.triOk(j) && lignes("missions/tri.txt")==source.sorted())
                "ob3.0" -> check(lire("secrets/config_partagee.txt")==Observatoire.configPartagee())
                "ob3.1" -> check("4:" in texte && "CLE_API" in texte)
                "ob3.2" -> check(Observatoire.secretParti(j) && lignes("secrets/config_partagee.txt")==
                    Observatoire.configPartagee().trimEnd().lines().filterNot{it.startsWith("CLE_API=")})
                "ob3.3" -> check(Observatoire.envOk(j) && !Observatoire.env600(j) &&
                    lire("secrets/.env").trim()=="CLE_API=exemple-pas-une-vraie-cle")
                "ob3.4" -> check(Observatoire.env600(j))
                "ob3.5" -> check(Observatoire.gitignoreOk(j) && lignes("secrets/.gitignore").count{it==".env"}==1)
                "ob3.6" -> check(texte=="25")
                "ob4.0" -> check(lire("chantier/a_nourrir.txt")==lire("chantier/.avant/a_nourrir.txt"))
                "ob4.1" -> check(lignes("chantier/a_nourrir.txt").size==6 && lignes("chantier/.avant/a_nourrir.txt").size==8)
                "ob4.2" -> check(texte==lire("chantier/journal_agent.txt").trimEnd())
                "ob4.3" -> differences("chantier/.avant/a_nourrir.txt","chantier/a_nourrir.txt")
                "ob4.4" -> note("refus")
                "ob4.5" -> note("valide")
                "ob4.6","ob4.7" -> check(Observatoire.etat(j).optBoolean("boucle_tel")==(cle=="ob4.6"))
                "ob5.0" -> check(lignes("devineur/exemples.txt").size==20)
                "ob5.1" -> check(texte.lines()==lignes("devineur/exemples.txt").take(5))
                "ob5.2","ob6.1","ob6.2" -> {
                    val fichier=if(cle=="ob5.2") "exemples" else "volcan"
                    val col=if(cle=="ob6.1") 2 else 3
                    val comptes=lignes("devineur/$fichier.txt").map{it.split(" ")[col]}.groupingBy{it}.eachCount()
                    check(texte.lines()==comptes.keys.sorted().map{"${comptes[it]} $it"}) {texte}
                }
                "ob5.3","ob6.3","ob6.6" -> {
                    val nom=if(cle=="ob6.3") "volcan.txt" else "exemples.txt"
                    val m=Observatoire.etat(j).getJSONObject("modele")
                    check(Observatoire.etat(j).getString("modele_de")==nom && m.getInt("n")==lignes("devineur/$nom").size)
                    check(lire("devineur/cerveau.txt").trimEnd()==Observatoire.cerveauLignes(m,nom).joinToString("\n").trimEnd())
                }
                "ob5.4" -> check(texte==lire("devineur/cerveau.txt").trimEnd())
                "ob5.5" -> check(t("ob.devine.trompe") in texte)
                "ob5.6" -> note("piege")
                "ob6.0" -> check(lignes("devineur/volcan.txt").size==12 && lignes("devineur/autres.txt").size==5)
                "ob6.4","ob6.7" -> {
                    val res=Observatoire.tester(Observatoire.etat(j).getJSONObject("modele"),lire("devineur/autres.txt"))
                    val n=res.count{it.devine==it.vrai}
                    check(res.size==5 && t("ob.devine.score","j" to n,"n" to 5,"pc" to n*20) in texte)
                    if(cle=="ob6.4") {scoreVolcan=n;check(n<5)} else {check(n==5 && n>scoreVolcan);note("score")}
                }
                "ob6.5" -> note("biais")
                "ob7.0" -> check(lignes("mots/histoire.txt")==Observatoire.corpusLignes())
                "ob7.1","ob7.2","ob7.3","ob7.4","ob7.5" -> {
                    val mots=Observatoire.motsDe(lire("mots/histoire.txt"))
                    val table=Observatoire.paires(mots)
                    when(cle) {
                        "ob7.1" -> check(texte.lines()==histogramme(mots))
                        "ob7.2" -> check(lignes("mots/mots.txt")==mots)
                        "ob7.3" -> check(texte.lines()==histogramme(mots.zipWithNext{a,b->"$a $b"}))
                        "ob7.4" -> check(Observatoire.suite(table,mot).first().first in texte)
                        "ob7.5" -> check(Observatoire.phrase(table,mot,gr,0).joinToString(" ") in texte)
                    }
                }
                "ob7.6" -> note("perroquet")
                "ob8.0" -> note("esprit")
                "ob8.1" -> check(questions.all{Observatoire.reponseAssistant(j,it.id,it.fausse) in texte})
                "ob8.2" -> check(texte=="20 exemples.txt")
                "ob8.3" -> check(texte=="2")
                "ob8.4" -> check("rm" in texte)
                "ob8.5" -> check(Observatoire.dansCarnet(j,"fausses") && Recompenses.etat(j).getJSONObject("exploits").has("observatoire.fausses"))
                "ob8.6" -> check(t("ob.confier.titre") in texte)
                "ob8.7" -> note("confier")
                "ob8.8" -> check(t("ob.nuances.titre") in texte)
                "ob8.9" -> note("nuances")
                "ob9.0" -> check(lire("equipe/tests.sh")==Observatoire.testsSh() && lignes("equipe/invites.txt").size==9)
                "ob9.1" -> note("decoupe")
                "ob9.2" -> note("consigne")
                "ob9.3" -> {
                    val liste=lignes("equipe/liste.txt")
                    check(liste.size==6 && liste==lignes("equipe/invites.txt").distinct().sorted())
                    check(lire("equipe/compte.txt").trim()=="9" && !Observatoire.compteOk(j))
                    check(liste.all{it in lire("equipe/invitations/$it.txt")})
                    check(Observatoire.copiesFaites(j) in 1..63)
                    val copie=Jeu(app)
                    Observatoire.emballe(copie,1000)
                    check(Observatoire.copiesFaites(copie)==63 && Observatoire.emballe(copie)==0)
                }
                "ob9.4" -> {
                    copies=Observatoire.copiesFaites(j)
                    check(lire("equipe/STOP").isNotBlank() && Observatoire.emballe(j)==0)
                }
                "ob9.5" -> check(texte==copies.toString())
                "ob9.6" -> check(texte==lire("equipe/journal_equipe.txt").trimEnd())
                "ob9.7" -> note("refus_equipe")
                "ob9.8" -> differences("equipe/invites.txt","equipe/liste.txt")
                "ob9.9" -> check(!Observatoire.equipeTestsOk(j))
                "ob9.10","ob9.11" -> check(Observatoire.equipeTestsOk(j) && lire("equipe/compte.txt").trim()=="6")
                "ob9.12" -> {
                    val rapport=lire("equipe/rapport_du_chef.txt")
                    check("Pixou" in rapport && "6" in rapport && "$copies" in rapport && Observatoire.copiesFaites(j)==copies)
                    note("bilan")
                }
            }
        }
        aile("observatoire")
        var reprises=0
        var annulations=0
        var erreursAttendues=0
        var trajets=0
        val verrou=bilan()
        for(cmd in listOf("assistant ../mission.txt","assistant mission.txt > /sdcard/rapport.txt",
            "assistant questions | sh","observatoire mission; id","devine-type apprends /proc/version",
            "devine-mot suite ../mot","agent lance && pwd","agent boucle 100","agent bilan > ../rapport.txt",
            "sh ../test.sh","sh tests.sh extra","chmod 777 .env","export CLE_API=x","echo .env >> ../.gitignore",
            "grep -n CLE /sdcard/config_partagee.txt","sed -i '/CLE_API/d' ../config_partagee.txt")) bloquer(cmd)
        erreur("agent bilan")
        check(verrou==bilan())
        for(id in (0..9).map{"ob$it"}) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                val cmd=reponses[cle] ?: e.cmd
                val interne=cle !in lectures
                val lieu=e.ou
                if(lieu!=null && Maison.rel(j,shell.dossier.path)!=lieu) {
                    if(interne) erreur(cmd)
                    taper("cd ~/terrain_terminagotchi/$lieu")
                    trajets++
                    check(Maison.rel(j,shell.dossier.path)==lieu)
                }
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(interne) {
                    val avant=bilan()
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    annuler(cmd)
                    annulations++
                    check(avant==bilan()) {"annulation $cle"}
                    verifierErreurs(cle,cmd)
                }
                if(e.echoue) erreursAttendues++
                if(cle in setOf("ob2.4","ob2.6","ob9.9","ob9.11")) {
                    val copie=Jeu(app)
                    val nom=if(id=="ob2") "missions/test.sh" else "equipe/tests.sh"
                    check(Observatoire.ecrire(copie,nom,"texte altéré"))
                    val avant=Observatoire.documents(copie)
                    check(Commandes(app,copie,{shell.dossier}).executer(cmd)!!.sansTour)
                    check(Observatoire.documents(copie)==avant)
                }
                val texte=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd).trimEnd()
                check(texte.isNotBlank() || cle=="ob0.0") {"réponse vide $cle"}
                effets(cle,texte)
                val avant=bilan()
                verifierReprise()
                reprises++
                check(avant==bilan() && essais.get()==0 && Phare.actifs().isEmpty()) {"reprise $cle"}
                check(listOf("missions","chantier","secrets","devineur","mots","equipe","coupole.txt",Observatoire.CARNET)
                    .none{File(j.terrain,"observatoire/$it").exists()}) {"document physique $cle"}
                if(interne) println("OK P111 $langue $cle "+e.cmd)
            }
            acquis(id)
        }
        check(annulations==68 && reprises==76 && erreursAttendues==5)
        val xp=j.xp
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile observatoire")
            erreur("agent bilan")
            verifierReprise()
            check(j.xp==xp && bilan()==fin && Histoire.fini(j,"observatoire"))
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it=="observatoire"}==1)
            check(Quetes.liste(q,"objets").count{it=="loupe_de_detective"}==1 && Quetes.liste(q,"titres").count{it=="chef_des_robots"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="observatoire" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.11 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, $trajets trajets, 5 échecs attendus, récompense unique")
    }
    parcoursObservatoire()
    fun parcoursTemps() {
        val initial=controles
        val lectures=setOf("tp0.0","tp0.1","tp0.2","tp1.2","tp2.1","tp3.8","tp5.1")
        val relatifs=setOf("tp4.8","tp5.6","tp5.8")
        val album=Temps.ALBUM
        val livre=Temps.GRIMOIRE
        val copie=Temps.COPIE
        val graine=Histoire.graine(j)
        val secret=Temps.ligneSecrete(graine)
        val debut="Jour 1\n"
        val reve="Jour 2 : un reve\n"
        val balade="Jour 2 : une balade\n"
        val grimoire=Temps.grimoireFinal(graine).getValue("grimoire.txt")
        val avantLettre="eb51c8df438dd920beceb5c9ef1e691531fa8a2d"
        val apresLettre="59b96ff1782835a2bc483e5f3332f1396b0abd1e"
        fun docs()=DocumentsJeu.documents(j).filterKeys{it.startsWith("temps/")}
        fun lire(rel:String)=docs()["temps/$rel"] ?: error("document virtuel absent $rel")
        fun depot(nom:String)=Temps.depot(j,nom) ?: error("dépôt virtuel absent $nom")
        fun tete(nom:String)=depot(nom).head() ?: error("aucune photo dans $nom")
        fun bilan()=listOf(docs(),Temps.carnet(j),listOf(album,livre,copie).map { nom ->
            Temps.depot(j,nom)?.let { d ->
                listOf(d.refHead(),d.head(),d.conflits(),d.cfg("user.name"),d.cfg("user.email"),
                    d.index.optString("chronique.txt"),d.index.optString("grimoire.txt"),
                    d.branches.optString("reve"),d.branches.optString("main"),d.objets.length(),
                    Temps.historique(j,nom),Temps.parents(j,nom))
            }
        })
        fun erreur(cmd:String) {
            val avant=bilan()
            suspendre(cmd)
            check(avant==bilan()) {"état du dépôt modifié par $cmd"}
        }
        var annulations=0
        var retablies=0
        var trajets=0
        var reprises=0
        var base=""
        var branche=""
        var principale=""
        var fusion=""
        var recit=""
        var finLivre=""
        fun effets(cle:String,texte:String) {
            when(cle) {
                "tp0.1" -> check("registre_du_temps.txt" in texte)
                "tp0.2" -> check(texte==lire("registre_du_temps.txt").trimEnd())
                "tp1.0" -> check(Temps.dansCarnet(j,"album"))
                "tp1.1" -> check(depot(album).refHead()=="main" && !Temps.aCommit(j,album))
                "tp1.3" -> check(depot(album).cfg("user.name")=="Apprenti du Temps" && depot(album).cfg("user.email")==null)
                "tp1.4" -> check(depot(album).cfg("user.email")=="apprenti@temps.invalid")
                "tp1.5" -> check(lire("album/chronique.txt")==debut && !depot(album).index.has("chronique.txt"))
                "tp1.6" -> check("chronique.txt" in texte && !Temps.aCommit(j,album))
                "tp1.7" -> check(depot(album).index.getString("chronique.txt")==Temps.blobSha(debut) && !Temps.aCommit(j,album))
                "tp1.8" -> {
                    base=tete(album)
                    check(Temps.nbCommits(j,album)==1 && Temps.parents(j,album).isEmpty())
                    check(Temps.montre(j,album,"HEAD","chronique.txt")==debut)
                }
                "tp2.0" -> {
                    finLivre=tete(livre)
                    check(Temps.nbCommits(j,livre)==6 && Temps.propre(j) && !Temps.retrouvee(j))
                    check(lire("grimoire/grimoire.txt")==grimoire && Temps.hashPerte(j)!=Temps.hashApparition(j))
                    check(tete(album)==base)
                }
                "tp2.2" -> check(Temps.historique(j,livre).all {it.take(7) in texte})
                "tp2.3" -> check(lire("grimoire/grimoire.txt")==grimoire+"gribouillis\n" && !Temps.propre(j))
                "tp2.4" -> check("+gribouillis" in texte.lines() && tete(livre)==finLivre)
                "tp2.5" -> check(lire("grimoire/grimoire.txt")==grimoire && Temps.propre(j))
                "tp2.6" -> check(texte.lines().size==2 && Temps.hashPerte(j).take(7) in texte && Temps.hashApparition(j).take(7) in texte)
                "tp2.7" -> check("-$secret" in texte.lines() && !Temps.retrouvee(j))
                "tp2.8" -> check(Temps.dansCarnet(j,"perdu") && Temps.hashPerte(j).take(7) in Temps.carnet(j))
                "tp2.9" -> {
                    check(Temps.retrouvee(j) && !Temps.sauvee(j) && tete(livre)==finLivre)
                    check(lire("grimoire/grimoire.txt")==Temps.montre(j,livre,Temps.hashPerte(j)+"~1","grimoire.txt"))
                }
                "tp2.10" -> {
                    check(Temps.sauvee(j) && Temps.nbCommits(j,livre)==7 && Temps.parents(j,livre)==listOf(finLivre))
                    check(Recompenses.etat(j).getJSONObject("exploits").has("temps.version"))
                }
                "tp3.0" -> check(Temps.dansCarnet(j,"branches"))
                "tp3.1" -> check(depot(album).refHead()=="reve" && tete(album)==base)
                "tp3.2" -> check(lire("album/chronique.txt")==debut+reve && Temps.montre(j,album,"main","chronique.txt")==debut)
                "tp3.3" -> {
                    branche=tete(album)
                    check(Temps.parents(j,album)==listOf(base) && Temps.enPlus(j,album,"main","reve")==1)
                }
                "tp3.4" -> check(tete(album)==base && depot(album).refHead()=="main" && lire("album/chronique.txt")==debut)
                "tp3.5" -> check(lire("album/chronique.txt")==debut+balade && Temps.montre(j,album,"reve","chronique.txt")==debut+reve)
                "tp3.6" -> {
                    principale=tete(album)
                    check(principale!=branche && Temps.parents(j,album)==listOf(base) && Temps.enPlus(j,album,"reve","main")==1)
                }
                "tp3.7" -> {
                    check(Temps.enFusion(j) && !Temps.resolu(j) && tete(album)==principale)
                    check("CONFLICT" in texte && "chronique.txt" in texte)
                }
                "tp3.8" -> {
                    check(texte==lire("album/chronique.txt").trimEnd() && !Temps.sansBornes(texte))
                    check(listOf("<<<<<<< HEAD","=======",">>>>>>> reve",balade.trim(),reve.trim()).all{it in texte.lines()})
                }
                "tp3.9" -> {
                    recit=lire("album/chronique.txt")
                    check(Temps.resolu(j) && Temps.enFusion(j) && Temps.sansBornes(recit))
                    check(recit==debut+balade+reve && Temps.gardeTout(recit,debut+balade,debut+reve))
                }
                "tp3.10" -> {
                    fusion=tete(album)
                    check(!Temps.enFusion(j) && Temps.parents(j,album)==listOf(principale,branche))
                    check(Temps.nbCommits(j,album)==4 && Temps.montre(j,album,"HEAD","chronique.txt")==recit)
                }
                "tp3.11" -> check(listOf(base,branche,principale,fusion).all{it.take(7) in texte} && "|/" in texte)
                "tp4.0" -> check(Temps.dansCarnet(j,"partage"))
                "tp4.1" -> check(tete(copie)==fusion && lire("$copie/chronique.txt")==recit && !Temps.amiDans(j,copie))
                "tp4.2" -> {
                    check(Temps.amiDans(j,copie) && !Temps.amiDans(j,album) && Temps.parents(j,copie)==listOf(fusion))
                    check(lire("$copie/chronique.txt")==recit+t("tp.ami.ligne")+"\n" && lire("album/chronique.txt")==recit)
                }
                "tp4.3" -> check(fusion.take(7) in texte && tete(copie).take(7) !in texte)
                "tp4.4" -> {
                    check(Temps.amiDans(j,album) && tete(album)==tete(copie) && Temps.nbCommits(j,album)==5)
                    check(lire("album/chronique.txt")==lire("$copie/chronique.txt") && depot(album).cfg("user.name")=="Apprenti du Temps")
                }
                "tp4.5" -> check(lire("album/.gitignore")=="*.tmp\n")
                "tp4.6" -> check(lire("album/brouillon.tmp").isEmpty() && docs()["temps/$copie/brouillon.tmp"]==null)
                "tp4.7" -> check("brouillon.tmp" !in texte && ".gitignore" in texte && !depot(album).index.has("brouillon.tmp"))
                "tp4.9" -> check("origin" in texte && "album" in texte && "://" !in texte && j.terrain.path !in texte)
                "tp4.10" -> check(Temps.dansCarnet(j,"bateau") && tete(album)==tete(copie))
                "tp5.0" -> check(lire("empreintes/mot.txt")=="temps\n" && lire("empreintes/repere.txt").isNotBlank())
                "tp5.2" -> check(texte==avantLettre)
                "tp5.3" -> check(texte.startsWith(avantLettre))
                "tp5.4" -> check(lire("empreintes/mot.txt")=="Temps\n")
                "tp5.5" -> check(texte==apresLettre)
                "tp5.7" -> check(texte==depot(album).corpsCommit(tete(album)).trimEnd() && "parent $fusion" in texte)
                "tp5.9" -> check(texte.lines().map{it.removePrefix("./")}.sorted()==listOf("mot.txt","nouveau.txt")) {texte}
                "tp5.10" -> {
                    val certif=lire("certificat_archiviste.txt")
                    check("Pixou" in certif && "5" in certif && Temps.bilanOk(j) && Temps.dansCarnet(j,"bilan"))
                }
            }
        }
        aile("temps")
        val verrou=bilan()
        val racine=Temps.dossier(j)
        for(p in listOf("../autre","album/../../autre","/sdcard/mot.txt","album\\autre")) {
            check(runCatching { FicheTemps(racine,p) }.exceptionOrNull() is IllegalArgumentException)
        }
        check(!Shell.exercice("touch brouillon.tmp") && Commandes.locale("touch brouillon.tmp"))
        val depart=shell.dossier
        for(cmd in listOf("cd ../copie_de_mon_ami","cd ../album","cd ../empreintes")) {
            check(shell.executer(cmd).isNotBlank() && shell.code==126 && shell.dossier==depart)
        }
        for(cmd in listOf("cd ../../album","cd ../album/..","cd ../autre","git init","git config --global user.name \"Apprenti du Temps\"","git config --list",
            "git clone https://example.invalid/album","git clone . ../../autre","git pull","git pull ../autre",
            "git push","git remote add origin https://example.invalid","git add ../chronique.txt",
            "git checkout main","git checkout HEAD -- ../grimoire.txt","git show HEAD:../chronique.txt",
            "git hash-object /sdcard/mot.txt","git cat-file -p ../album","git reset --hard",
            "git restore ../grimoire.txt","find / -type f -newer repere.txt","temps grimoire neuf",
            "printf 'autre' | sha1sum","sed -i 'd' chronique.txt")) bloquer(cmd)
        erreur("temps bilan")
        check(verrou==bilan())
        for(id in (0..5).map{"tp$it"}) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                val cmd=when(cle) {
                    "tp2.7","tp2.8","tp2.9" -> e.cmd.replace("?",Temps.hashPerte(j).take(7))
                    else -> e.cmd
                }
                val interne=cle !in lectures && cle !in relatifs
                val lieu=e.ou
                if(e.ici==null && lieu!=null && Maison.rel(j,shell.dossier.path)!=lieu) {
                    if(interne) erreur(cmd)
                    taper("cd ~/terrain_terminagotchi/$lieu")
                    trajets++
                    check(Maison.rel(j,shell.dossier.path)==lieu)
                }
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(interne) {
                    val avant=bilan()
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    annuler(cmd)
                    annulations++
                    check(avant==bilan()) {"annulation $cle"}
                }
                when(cle) {
                    "tp1.3" -> erreur("git commit -m \"Jour 1\"")
                    "tp2.7","tp2.8","tp2.9" -> {
                        erreur(e.cmd)
                        erreur(e.cmd.replace("?",Temps.hashApparition(j).take(7)))
                    }
                    "tp3.9" -> erreur("git commit -am \"Reunit les deux histoires\"")
                    "tp4.2" -> erreur("git pull ../copie_de_mon_ami")
                    "tp5.7" -> erreur("temps bilan")
                }
                val texte=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd).trimEnd()
                if(e.ici!=null) check(Maison.rel(j,shell.dossier.path)==e.ici) {"destination $cle"}
                effets(cle,texte)
                val avant=bilan()
                verifierReprise()
                reprises++
                check(avant==bilan() && essais.get()==0 && Phare.actifs().isEmpty()) {"reprise $cle"}
                if(cle !in lectures && cle!="tp4.6") {
                    retablies++
                    println("OK P112 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
        }
        check(annulations==47 && retablies==49 && reprises==57)
        check(docs().keys.none { "/.git/" in it })
        // Le décor synthétique peut contenir la porte, jamais de dépôt sur disque.
        for (rel in Temps.rayons + docs().keys) check(!File(j.terrain,rel).exists()) {rel}
        val xp=j.xp
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile temps")
            erreur("temps bilan")
            verifierReprise()
            check(j.xp==xp && bilan()==fin && Histoire.fini(j,"temps"))
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it=="temps"}==1)
            check(Quetes.liste(q,"objets").count{it=="pendule"}==1 && Quetes.liste(q,"titres").count{it=="archiviste_du_temps"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="temps" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.12 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, $trajets trajets, récompense unique")
    }
    parcoursTemps()
    fun parcoursGuilde() {
        val initial=controles
        val lectures=setOf("gu0.0","gu0.1","gu0.2","gu1.2","gu3.1","gu4.1","gu5.1")
        val gr=Histoire.graine(j)
        val libertes=Guilde.libertesCartes(gr)
        val gratuit=Guilde.gratuitCartes(gr)
        val logiciels=listOf("bash","git","python3","gcc","firefox")
        val faute=Guilde.faute(gr)
        val faux=faute.getString("faux")
        val juste=faute.getString("juste")
        val original=Guilde.texteContribution(gr)
        val corrige=Guilde.texteContribution(gr,true)
        val piece=Guilde.piece(gr)
        val volume=piece.longueur*piece.largeur*piece.epaisseur
        val (disque,go)=Guilde.cleDisque(gr)
        val sauvegarde=Guilde.disques(gr).single{it.rm==1 && it.type=="disk" && it.nom!=disque}.nom
        val image=Guilde.IMAGE
        val usb=Guilde.CLE
        val exemple=Guilde.imageOctets()
        val empreinte=Guilde.imageSha()
        val extraits=Guilde.donnees().getJSONObject("extraits")
        val fichiers=extraits.keys().asSequence().associateWith {extraits.getString(it)}
        val licences=Guilde.donnees().getJSONObject("licences_du_jeu").getJSONObject("fichiers")
        check(logiciels.size==Guilde.aTrouver() && piece.trouY==piece.largeur/2 && exemple.size==65536)
        val reponses=mapOf(
            "gu1.1" to "guilde libertes "+libertes.joinToString(" "){it.rep},
            "gu1.5" to "guilde gratuit "+gratuit.joinToString(" "){it.rep},
            "gu2.5" to "guilde faim satiete",
            "gu4.2" to "sed -i 's/$faux/$juste/' langues/fr.txt",
            "gu5.2" to "guilde trou ${piece.trouX} ${piece.trouY}",
            "gu5.3" to "guilde volume $volume",
            "gu6.5" to "guilde disque $disque")
        fun lire(rel:String)=Guilde.documents(j)["guilde/$rel"] ?: error("document virtuel absent $rel")
        fun octets(nom:String)=Guilde.octets(j,"vieux_pc/$nom")
        fun bilan()=listOf(Guilde.documents(j).toMap(),Guilde.carnet(j),Guilde.licencesTrouvees(j),
            octets(image)?.contentHashCode(),octets(usb)?.contentHashCode(),Guilde.contributionPrete(j))
        fun erreur(cmd:String) {
            val avant=bilan()
            suspendre(cmd)
            check(avant==bilan()) {"erreur non neutre $cmd"}
        }
        var annulations=0
        var reprises=0
        var retablies=0
        var trajets=0
        fun preparer(cmd:String) {
            val avant=bilan()
            for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
            annuler(cmd)
            annulations++
            check(avant==bilan()) {"annulation $cmd"}
        }
        fun reprise(cle:String) {
            val avant=bilan()
            verifierReprise()
            reprises++
            check(avant==bilan() && essais.get()==0 && Phare.actifs().isEmpty()) {"reprise $cle"}
            if(octets(image)!=null) check(exemple.contentEquals(octets(image)))
            if(Guilde.cleCopiee(j)) check(exemple.contentEquals(octets(usb)))
        }
        fun effets(cle:String,texte:String) {
            fun note(nom:String)=check(Guilde.dansCarnet(j,nom)) {"note $cle $nom"}
            when(cle) {
                "gu0.1" -> check("mur_des_plans.txt" in texte && "petit_projet" in texte)
                "gu0.2" -> check(texte==lire("mur_des_plans.txt").trimEnd())
                "gu1.0" -> check(libertes.all{t("gu.situation.${it.id}") in texte})
                "gu1.1" -> note("libertes")
                "gu1.2" -> check(texte==lire("petit_projet/LICENSE").trimEnd() && "MIT" in texte)
                "gu1.4" -> check(gratuit.all{t("gu.gratuit.${it.id}") in texte})
                "gu1.5" -> note("gratuit")
                "gu1.6" -> {
                    check(listOf("GNU GPL","GPL-3.0-or-later","BY-NC-SA 4.0").all{it in texte})
                    check(Guilde.licencesTrouvees(j)==(logiciels+"terminagotchi").sorted())
                }
                "gu2.0" -> note("depot")
                "gu2.1" -> {
                    check(fichiers.all{(nom,contenu)->lire("code_du_jeu/$nom")==contenu})
                    check(listOf("LICENSE","LICENSE-images.md").all{lire("code_du_jeu/$it")==licences.getString(it)})
                    note("copie")
                }
                "gu2.2" -> check(fichiers.keys.all{it.substringAfterLast('/') in texte} && "LICENSE" in texte)
                "gu2.3" -> {
                    val chemins=fichiers.filterValues{"faim" in it}.keys.map{"code_du_jeu/$it"}
                    check(texte.lines().sorted()==chemins.sorted()) {texte}
                }
                "gu2.4" -> check(texte=="code_du_jeu/pc/tg/satiete.py:98:def etat_de(faim, veille=False):") {texte}
                "gu2.5" -> {note("faim");check("satiete.py" in texte)}
                "gu2.6" -> check(texte==fichiers.getValue("pc/tg/satiete.py").lines().take(40).joinToString("\n").trimEnd())
                "gu2.7" -> check(texte==licences.getString("LICENSE").lines().take(10).joinToString("\n").trimEnd())
                "gu3.0" -> note("compiler")
                "gu3.1" -> check(texte==Guilde.bonjourC().trimEnd())
                "gu3.2" -> {
                    note("gcc")
                    check("gcc" in texte && Guilde.documents(j)["guilde/atelier/bonjour"]==null && essais.get()==0)
                }
                "gu4.0" -> check(lire("contribution/.origine/fr.txt")==original && !Guilde.corrigee(j))
                "gu4.1" -> check(texte==original.trimEnd() && faux in texte)
                "gu4.2" -> {
                    check(lire("contribution/.origine/fr.txt")==original && lire("contribution/langues/fr.txt")==corrige)
                    check(Guilde.corrigee(j) && !Guilde.contributionPrete(j))
                }
                "gu4.3" -> {
                    val avant=original.lines().single{it !in corrige.lines()}
                    val apres=corrige.lines().single{it !in original.lines()}
                    check(avant in texte && apres in texte && !Guilde.contributionPrete(j))
                }
                "gu4.4" -> check(Guilde.contributionPrete(j) && "guilde.artisan" in Recompenses.etat(j).getJSONObject("exploits").keys().asSequence().toList())
                "gu5.0" -> check(t("gu.piece.mesures","L" to piece.longueur,"l" to piece.largeur,"h" to piece.epaisseur) in texte)
                "gu5.1" -> check(texte==Guilde.scadTexte(gr,j.nom).trimEnd() && "cylinder" in texte)
                "gu5.2" -> note("trou")
                "gu5.3" -> note("volume")
                "gu5.4" -> {
                    val stl=lire("fabrique/porte_cle.stl")
                    val infos=Guilde.stlInfos(stl.toByteArray())!!
                    check(!infos.binaire && infos.n==12 && infos.dims==listOf(piece.longueur,piece.largeur,piece.epaisseur).map{it.toDouble()})
                    check(t("gu.stl.par_le_jeu") in texte)
                }
                "gu5.5" -> check(texte==lire("fabrique/porte_cle.stl").lines().take(3).joinToString("\n"))
                "gu6.0" -> note("vieux_pc")
                "gu6.1" -> {
                    check(exemple.contentEquals(octets(image)) && ByteArray(131072).contentEquals(octets(usb)))
                    check(lire("vieux_pc/$image.sha256")=="$empreinte  $image\n" && !Guilde.cleCopiee(j))
                    check(listOf(image,usb).all{Guilde.documents(j)["guilde/vieux_pc/$it"]==null})
                }
                "gu6.2" -> check(texte=="$empreinte  $image")
                "gu6.3" -> check(texte=="$image: OK")
                "gu6.4" -> {
                    check(Guilde.disques(gr).all{it.nom in texte} && t("gu.disques.fictif") in texte)
                    check(t("gu.disques.question","go" to go) in texte)
                }
                "gu6.5" -> {note("disque");check(!Guilde.cleCopiee(j) && ByteArray(131072).contentEquals(octets(usb)))}
                "gu6.6" -> {
                    check(Guilde.cleCopiee(j) && exemple.contentEquals(octets(usb)))
                    check("65536" in texte && usb in texte)
                }
                "gu6.7" -> check(texte.lines()==listOf("$empreinte  $image","$empreinte  $usb"))
                "gu6.8" -> {
                    val certificat=lire("vieux_pc/certificat_pc_sauve.txt")
                    check("Pixou" in certificat && empreinte.take(16) in certificat)
                    note("certificat")
                }
            }
        }
        aile("guilde")
        val verrou=bilan()
        for(cmd in listOf("guilde licence ../bash","guilde faim ../satiete.py","guilde disque /dev/$disque",
            "guilde gcc bonjour.c","guilde copie /tmp","gcc bonjour.c","./bonjour","make","openscad porte_cle.scad",
            "sed -i 's/$faux/$juste/' ../langues/fr.txt","sed -i 's/$faux/$juste/' .origine/fr.txt",
            "lsblk","dd if=$image of=/dev/$disque bs=64k","dd if=$image of=../$usb bs=64k",
            "dd if=$image of=$usb bs=1","sha256sum /sdcard/$image","sha256sum -c ../$image.sha256")) bloquer(cmd)
        erreur("guilde certificat")
        check(verrou==bilan())
        for(id in (0..6).map{"gu$it"}) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                val cmd=reponses[cle] ?: e.cmd
                val interne=cle !in lectures
                val lieu=e.ou
                if(e.ici==null && lieu!=null && Maison.rel(j,shell.dossier.path)!=lieu) {
                    if(interne) erreur(cmd)
                    taper("cd ~/terrain_terminagotchi/$lieu")
                    trajets++
                    check(Maison.rel(j,shell.dossier.path)==lieu)
                }
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(cle=="gu1.3") {
                    erreur("guilde licence licornesoft")
                    for((i,nom) in logiciels.withIndex()) {
                        check(Histoire.leconId(j)==id && j.etape==3 && id !in Histoire.faits(j))
                        val demande="guilde licence $nom"
                        preparer(demande)
                        val texte=corps(sim(demande,e.cmd))
                        check(nom in texte && Guilde.nomLicence(Guilde.licenceCatalogue(nom)!!) in texte)
                        check(Guilde.licencesTrouvees(j)==logiciels.take(i+1).sorted())
                        reprise("$cle/$nom")
                        val xp=j.xp
                        erreur(demande)
                        check(j.xp==xp && Guilde.carnet(j).lines().count{it.startsWith("[licence] $nom ")}==1)
                    }
                    check(j.etape==4 && Histoire.leconId(j)==id && id !in Histoire.faits(j))
                } else {
                    if(interne) preparer(cmd)
                    when(cle) {
                        "gu1.1" -> erreur("guilde libertes "+libertes.reversed().joinToString(" "){it.rep})
                        "gu1.5" -> erreur("guilde gratuit "+gratuit.joinToString(" "){if(it.rep=="p") "l" else "p"})
                        "gu2.5" -> erreur("guilde faim aura.py")
                        "gu4.2" -> erreur("sed -i 's/$juste/$faux/' langues/fr.txt")
                        "gu5.2" -> erreur("guilde trou 1 1")
                        "gu5.3" -> erreur("guilde volume ${volume+1}")
                        "gu6.5" -> {
                            for(nom in listOf("nvme0n1","nvme0n1p1",sauvegarde,disque+"1")) erreur("guilde disque $nom")
                            erreur("dd if=$image of=$usb bs=64k")
                        }
                        "gu6.6" -> erreur("guilde certificat")
                    }
                    val texte=if(interne) corps(sim(cmd,e.cmd)) else taper(cmd).trimEnd()
                    effets(cle,texte)
                    reprise(cle)
                }
                if(interne) {
                    retablies++
                    println("OK P113 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==38 && retablies==34 && reprises==45)
        for (rel in Guilde.documents(j).keys + listOf("guilde/vieux_pc/$image","guilde/vieux_pc/$usb")) {
            check(!File(j.terrain,rel).exists()) { "document sorti du profil $rel" }
        }
        check(!Guilde.ecrire(j,"../temps/album/chronique.txt","refus"))
        check(!Guilde.ecrire(j,"vieux_pc/$usb",byteArrayOf(42)))
        check(!Guilde.ecrire(j,"code_du_jeu/pc/tg/satiete.py","refus"))
        check(Guilde.octets(j,"/sdcard/exemple")==null && Guilde.cleCopiee(j) && Temps.bilanOk(j))
        val xp=j.xp
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile guilde")
            erreur("guilde certificat")
            erreur("guilde licence bash")
            verifierReprise()
            check(j.xp==xp && bilan()==fin && Histoire.fini(j,"guilde"))
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it=="guilde"}==1)
            check(Quetes.liste(q,"objets").count{it=="boite_a_outils"}==1 && Quetes.liste(q,"titres").count{it=="batisseur_libre"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="guilde" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.13 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, $trajets trajets, récompense unique")
    }
    parcoursGuilde()
    fun parcoursControle() {
        val initial=controles
        val lectures=setOf("ct5.1","ct8.6")
        val dejaAdmis=lectures+setOf("ct6.0","ct7.2")
        val gr=Histoire.graine(j)
        val situation=Controle.cronSituation(gr)
        val cron=situation.getString("rep")
        val question=t("ct.cron.question","situation" to t("ct.cron.s."+situation.getString("id")))
        val ronde="*/15 * * * * echo RONDE >> ronde.log"
        val familles=Controle.famillesCartes(gr)
        val rayons=Controle.rayonsCartes(gr)
        val colis=Controle.construireColis(gr)
        val ordre=Controle.unOrdre(colis)
        val lea="lea:x:1001:1001::/home/lea:/bin/bash"
        val reponses=mapOf(
            "ct5.2" to "controle cron \"$cron\"",
            "ct6.1" to "controle distribution android",
            "ct6.3" to "controle familles "+familles.joinToString(" "){it.rep},
            "ct6.7" to "controle useradd lea",
            "ct8.2" to "controle construire "+ordre.joinToString(" "),
            "ct8.7" to "controle rayons "+rayons.joinToString(" "){it.rep})
        check(!Controle.cronOk("0 1 * * *",gr) && Controle.cronOk(cron,gr))
        check(ordre.size==4 && colis.all{(nom,besoins)->besoins.all{ordre.indexOf(it)<ordre.indexOf(nom)}})
        val atelier=File(j.terrain,"controle")
        val acquisTemps=DocumentsJeu.documents(j).filterKeys{it.startsWith("temps/")}
        val acquisGuilde=Guilde.documents(j).toMap()
        fun garde() {
            check(!atelier.exists() || atelier.listFiles()?.isEmpty()==true) {"dossier de contrôle non vide"}
            check(Histoire.fini(j,"temps") && Histoire.fini(j,"guilde") && Temps.bilanOk(j) && Guilde.cleCopiee(j))
            check(acquisTemps==DocumentsJeu.documents(j).filterKeys{it.startsWith("temps/")} && acquisGuilde==Guilde.documents(j))
            check(essais.get()==0 && Phare.actifs().isEmpty())
        }
        fun lire(nom:String)=Controle.documents(j)["controle/$nom"] ?: error("document manquant $nom")
        fun journal()=PosteSimule.documents(j).getValue("controle/carnet_de_bord.log")!!.trimEnd().lines()
        fun bilan()=listOf(Controle.documents(j).toMap(),PosteSimule.documents(j).toMap(),
            Controle.registre(j),Controle.vivants(j),Controle.etat(j).getInt("vague"),
            Controle.etat(j).getJSONArray("arretes").toString(),Histoire.faits(j).toList(),j.xp,j.total,j.etape)
        fun erreur(cmd:String):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && avant==bilan()) {"erreur non neutre $cmd"}
            check(fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            return corps(r.texte)
        }
        var annulations=0
        var reprises=0
        var retablies=0
        fun preparer(cmd:String) {
            val avant=bilan()
            for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
            annuler(cmd)
            annulations++
            check(avant==bilan()) {"annulation $cmd"}
        }
        fun reprise(cle:String) {
            val avant=bilan()
            verifierReprise()
            reprises++
            check(avant==bilan()) {"reprise $cle"}
            garde()
        }
        fun verifierColis(texte:String) {
            check(colis.all{(nom,besoins)->nom in texte && besoins.all{it in texte}}) {texte}
        }
        fun verifierRayons(texte:String) {
            check(rayons.all{t("ct.rayons.def."+it.id) in texte}) {texte}
        }
        fun verifierPs(texte:String) {
            check("PID" in texte)
            for((pid,nom) in Controle.vivants(j)) check(texte.lines().any{"$pid" in it && nom in it})
        }
        fun verifierErreurs(cle:String) {
            when(cle) {
                "ct5.2" -> {
                    check(question in erreur("controle cron"))
                    erreur("controle cron \"0 1 * * *\"")
                }
                "ct6.1" -> erreur("controle distribution fedora")
                "ct6.3" -> erreur("controle familles "+familles.joinToString(" "){if(it.rep=="a") "d" else "a"})
                "ct6.7" -> erreur("controle useradd capitaine")
                "ct8.2" -> {
                    verifierColis(erreur("controle construire"))
                    erreur("controle construire "+ordre.reversed().joinToString(" "))
                }
                "ct8.7" -> {
                    verifierRayons(erreur("controle rayons"))
                    erreur("controle rayons "+rayons.reversed().joinToString(" "){it.rep})
                }
                "ct7.0" -> erreur("controle tableau")
                "ct7.1" -> erreur("kill "+Controle.suspectsVivants(j).first().first)
            }
        }
        val journalAvant=journal()
        fun effets(cle:String,texte:String) {
            fun note(nom:String)=check(Controle.dansRegistre(j,nom)) {"note $cle $nom"}
            when(cle) {
                "ct5.0" -> {
                    check(question in texte && t("ct.reveils.jamais_lance") in texte)
                    note("reveils")
                }
                "ct5.1" -> check(texte==Controle.reveilsTexte().trimEnd())
                "ct5.2" -> {note("cron");check(cron in texte && lire("reveils.crontab")==Controle.reveilsTexte())}
                "ct5.3" -> {
                    val tableau=lire("reveils.crontab")
                    check(tableau==Controle.reveilsTexte()+ronde+"\n")
                    val lignes=Controle.lignesCrontab(tableau)
                    check(lignes.size==3 && lignes.all{it.second})
                    val depart=java.time.LocalDateTime.of(2030,1,1,10,16)
                    check(Controle.prochaine(ronde,depart)==depart.withMinute(30))
                }
                "ct5.4" -> check(ronde in texte && t("ct.reveils.jamais_lance") in texte)
                "ct6.0" -> check(texte.startsWith("16") && "Android" in texte)
                "ct6.1" -> {note("distribution");check("Android" in texte)}
                "ct6.2" -> check(listOf("Fedora","Ubuntu","Debian","AlmaLinux","Arch Linux").all{it in texte})
                "ct6.3" -> {note("familles");check(familles.all{t("ct.famille."+it.rep) in texte})}
                "ct6.4" -> note("installer")
                "ct6.5" -> note("magasin")
                "ct6.6" -> {note("services");check(lire("equipage.txt")==Controle.equipageTexte())}
                "ct6.7" -> {
                    note("useradd")
                    check(lea in texte && lire("equipage.txt")==Controle.equipageTexte()+lea+"\n")
                    check(Controle.nouveauxMembres(lire("equipage.txt"))==listOf("lea"))
                    erreur("controle useradd lea")
                }
                "ct6.8" -> check(texte.lines()==lire("equipage.txt").trimEnd().lines().takeLast(2))
                "ct8.0" -> {note("colis");check(t("ct.colis.signature") in texte)}
                "ct8.1" -> {note("dependances");verifierColis(texte)}
                "ct8.2" -> {note("construire");check(ordre.joinToString(" → ") in texte)}
                "ct8.3" -> note("depots")
                "ct8.4" -> note("formats")
                "ct8.5" -> {note("conteneurs");check(t("ct.conteneurs.aucun") in texte)}
                "ct8.6" -> check(texte==Controle.containerfileTexte().trimEnd() && lire("Containerfile").trimEnd()==texte)
                "ct8.7" -> {note("rayons");verifierRayons(texte)}
                "ct7.0" -> {
                    val attendus=Controle.pidsSimules(gr,1)
                    check(Controle.dansRegistre(j,"vague","lancee") && Controle.etat(j).getInt("vague")==1)
                    check(Controle.vivants(j).associate{it.second to it.first}==attendus && attendus.keys.all{it in texte})
                    val log=journal()
                    check(log.take(journalAvant.size)==journalAvant && log.size==journalAvant.size+4)
                    val ajouts=log.drop(journalAvant.size)
                    check(Controle.suspectsVivants(j).all{(_,nom)->ajouts.any{"ALERTE $nom" in it}})
                    check(ajouts.any{"INFO "+Controle.VEILLEUR in it})
                }
                "ct7.1" -> verifierPs(texte)
                "ct7.3" -> {
                    check(t("ct.tableau.gagne") in texte && t("ct.tableau.veilleur.oui") in texte)
                    check(Controle.dansRegistre(j,"tableau","gagne") && Controle.veilleurVivant(j))
                    check(Recompenses.etat(j).getJSONObject("exploits").has("controle.vague"))
                }
            }
            check(Controle.documents(j)["controle/ronde.log"]==null)
        }
        aile("controle")
        erreur("controle reveils")
        taper("cd ~/terrain_terminagotchi/controle")
        garde()
        check(Controle.vivants(j).isEmpty())
        val verrou=bilan()
        for(cmd in listOf("crontab -l","crontab reveils.crontab","controle cron \"0 1 * * * id\"",
            "echo \"*/15 * * * * id\" >> reveils.crontab","useradd lea","controle useradd ../lea",
            "controle distribution /etc/os-release","getprop ro.serialno","systemctl status",
            "docker build .","apt install paquet","controle magasin install","kill 1","kill -9 4242",
            "kill 4242 4243 4244","ps -ef","controle ps /proc","controle tableau; id")) bloquer(cmd)
        erreur("kill 4242")
        check(verrou==bilan())
        for(id in listOf("ct5","ct6","ct8","ct7")) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(cle=="ct7.2") {
                    val suspects=Controle.suspectsVivants(j)
                    val veilleur=Controle.vivants(j).single{it.second==Controle.VEILLEUR}
                    val log=journal()
                    check(suspects.size==3)
                    erreur("kill ${veilleur.first}")
                    erreur("kill 4242 4249")
                    erreur("controle tableau")
                    for((i,cible) in suspects.withIndex()) {
                        check(j.etape==2 && Controle.suspectsVivants(j)==suspects.drop(i))
                        verifierPs(erreur("controle ps"))
                        val cmd="kill ${cible.first}"
                        preparer(cmd)
                        val texte=corps(sim(cmd,e.cmd))
                        check(cible.second in texte && Controle.suspectsVivants(j)==suspects.drop(i+1))
                        check(Controle.veilleurVivant(j) && journal()==log)
                        reprise("$cle/$i")
                        erreur(cmd)
                        if(i<2) {
                            check(cible.second !in erreur("controle ps"))
                            erreur("kill ${veilleur.first}")
                        }
                    }
                    check(j.etape==3 && Controle.vivants(j)==listOf(veilleur))
                    continue
                }
                val cmd=reponses[cle] ?: e.cmd
                if(cle !in lectures) preparer(cmd)
                verifierErreurs(cle)
                val texte=if(cle in lectures) taper(cmd).trimEnd() else corps(sim(cmd,e.cmd))
                effets(cle,texte)
                reprise(cle)
                if(cle !in dejaAdmis) {
                    retablies++
                    println("OK P114 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==26 && retablies==22 && reprises==28)
        val xp=j.xp
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile controle")
            erreur("controle tableau")
            erreur("controle alerte")
            verifierReprise()
            garde()
            check(j.xp==xp && bilan()==fin && Histoire.fini(j,"controle"))
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it=="controle"}==1)
            check(Quetes.liste(q,"objets").count{it=="pupitre"}==1 && Quetes.liste(q,"titres").count{it=="admin_du_poste"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="controle" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.14 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, récompense unique")
    }
    parcoursControle()
    fun parcoursMachines() {
        val initial=controles
        val gr=Histoire.graine(j)
        val besoin=Machines.besoinEpreuve(gr)
        val choix=mapOf("jouer" to "P2 C1 M2 S1 G1 A2","dessiner" to "P2 C1 M2 S2 G0 A1",
            "serveur" to "P3 C2 M3 S3 G0 A2","robot" to "P4 C3 M3 S1 G0 A1").getValue(besoin)
        val drapeau=Machines.drapeau(gr)
        val faux=if(drapeau=="TG{robot-00000000}") "TG{robot-00000001}" else "TG{robot-00000000}"
        val disque="ferme/disque_2"
        val loin="ferme/loin"
        val supports=listOf("",disque,loin)
        val archive="sauvegarde.tar.gz"
        val somme="sauvegarde.sha256"
        val verifier="sha256sum -c $somme"
        val extraire="tar xzf $archive -C ../.."
        val lectures=setOf("sm9.0","sm9.6")
        val temoins=Controle.documents(j).toMap()
        val salle=File(j.terrain,"machines")
        fun garde() {
            check(!salle.exists() || salle.listFiles()?.isEmpty()==true) {"documents machines hors profil"}
            check(temoins==Controle.documents(j) && Histoire.fini(j,"controle"))
            check(essais.get()==0 && Phare.actifs().isEmpty())
        }
        fun bilan()=listOf(Machines.documents(j).toMap(),Machines.carnet(j),
            Machines.etat(j).optJSONArray("choix")?.toString(),Machines.etat(j).optInt("demarrages"),
            supports.map{SauvegardeSimulee.archive(j,it)?.contentHashCode() to SauvegardeSimulee.copieValide(j,it)},
            Histoire.faits(j).toList(),j.xp,j.total,j.etape)
        fun erreur(cmd:String):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && avant==bilan()) {"erreur non neutre $cmd"}
            check(fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            return corps(r.texte)
        }
        fun alterer(cmd:String) {
            val autre=Jeu(app)
            val terminal=Commandes(app,autre,{shell.dossier})
            val profil=autre.module("sauvegardeMachines")
            val cle="$loin/$somme"
            val bonne=profil.getString(cle)
            profil.put(cle,(if(bonne.startsWith("0")) "1" else "0")+bonne.drop(1))
            check(!SauvegardeSimulee.copieValide(autre,loin))
            val avant=autre.extra.toString()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=terminal.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && avant==autre.extra.toString()) {"empreinte altérée $cmd"}
            check(fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            check(SauvegardeSimulee.copieValide(j,loin))
        }
        var original=""
        var octets=byteArrayOf()
        var hash=""
        fun copies(vararg attendues:String) {
            val docs=Machines.documents(j)
            for(rel in supports) {
                val racine=if(rel.isEmpty()) "machines/" else "machines/$rel/"
                val copie=SauvegardeSimulee.archive(j,rel)
                val presente=rel in attendues
                check(SauvegardeSimulee.copieValide(j,rel)==presente)
                if(presente) {
                    check(copie!=null && copie.contentEquals(octets))
                    check(docs[racine+archive]=="")
                    check(docs.getValue(racine+somme).trim().split(Regex("\\s+"))==listOf(hash,archive))
                } else {
                    check(copie==null && racine+archive !in docs)
                }
            }
        }
        fun effets(cle:String,texte:String) {
            val carnet=Machines.carnet(j)
            when(cle) {
                "sm7.0" -> check(Machines.dansCarnet(j,"adulte") && t("ma.adulte.titre") in texte && "podman" in texte)
                "sm7.1" -> check(Machines.dansCarnet(j,"histoire_conteneur") && "alpine" in texte && t("ma.conteneur.image") in texte)
                "sm7.2" -> check(Machines.dansCarnet(j,"vm") && (1..7).all{t("ma.vm.etape$it") in texte})
                "sm8.0" -> check("16Gi" in texte && "Termina" in texte)
                "sm8.1" -> check("M\t." in texte)
                "sm8.2" -> check(Machines.dansCarnet(j,"ferme") && t("ma.ferme.redondance") in texte && t("ma.ferme.froid") in texte)
                "sm8.3" -> check(Machines.dansCarnet(j,"energie") && (1..4).all{t("ma.energie.geste$it") in texte})
                "sm9.0" -> {
                    check("disque_2" in texte && "loin" in texte)
                    check(Machines.lire(j,"$disque/LISEZMOI.txt").trim()==t("ma.meuble.disque_2").trim())
                    check(Machines.lire(j,"$loin/LISEZMOI.txt").trim()==t("ma.meuble.loin").trim())
                    original=Machines.lire(j,"collection.txt")
                    check(original.startsWith(Machines.MARQUE) && original==Machines.collectionTexte(j))
                    copies()
                }
                "sm9.1" -> {
                    octets=checkNotNull(SauvegardeSimulee.archive(j,"")).copyOf()
                    check(octets.isNotEmpty() && !SauvegardeSimulee.copieValide(j,""))
                    check(Machines.documents(j)["machines/$archive"]=="" && "machines/$somme" !in Machines.documents(j))
                    hash=java.security.MessageDigest.getInstance("SHA-256").digest(octets).joinToString(""){"%02x".format(it)}
                }
                "sm9.2" -> copies("")
                "sm9.3" -> copies("",disque)
                "sm9.4" -> {
                    copies("",disque,loin)
                    check(Machines.lire(j,"collection.txt")==original)
                }
                "sm9.5" -> {
                    copies(loin)
                    check("[panne] 3-3-1 (ok)" in carnet && t("ma.panne.sauvee") in texte)
                    check(Machines.lire(j,"collection.txt").trim()==t("ma.panne.cendres").trim() && !SauvegardeSimulee.restauree(j))
                }
                "sm9.6" -> check(Maison.rel(j,shell.dossier.path)=="machines/$loin")
                "sm9.7" -> {
                    copies(loin)
                    check("$archive: OK" in texte && Machines.lire(j,"collection.txt")!=original)
                }
                "sm9.8" -> {
                    copies(loin)
                    check(SauvegardeSimulee.restauree(j) && Machines.lire(j,"collection.txt")==original)
                }
                "sm10.0" -> check(t("ma.besoin.$besoin") in texte && choix.split(" ").all{it in texte})
                "sm10.1" -> {
                    check("[monte] $choix (ok)" in carnet && t("ma.monte.pret") in texte)
                    val composants=Machines.etat(j).getJSONArray("choix")
                    check((0 until composants.length()).joinToString(" "){composants.getString(it)}==choix)
                    check(Machines.etat(j).optInt("demarrages")==0)
                }
                "sm10.2" -> {
                    check("[demarre] $choix (ok)" in carnet && drapeau in texte && t("ma.demarre.ok") in texte)
                    check(Machines.etat(j).getInt("demarrages")==1)
                    check(Recompenses.etat(j).getJSONObject("exploits").has("machines.premier_demarrage"))
                }
                "sm10.3" -> check(Machines.dansCarnet(j,"drapeau") && t("ma.drapeau.ok") in texte)
                else -> error(cle)
            }
        }
        var annulations=0
        var reprises=0
        var retablies=0
        aile("machinerie")
        erreur("machines adulte")
        taper("cd ~/terrain_terminagotchi/machines")
        garde()
        val verrou=bilan()
        for(cmd in listOf("podman ps","virsh list","qemu-img info disque","du -sh /","df -h /",
            "tar czf $archive ../collection.txt","tar xzf $archive -C ../../..","sha256sum -c ../$somme",
            "cp $archive $somme ../","machines panne ../","machines vm /proc/version","machines drapeau ../")) bloquer(cmd)
        check(verrou==bilan())
        for(id in listOf("sm7","sm8","sm9","sm10")) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(e.ou!=null && Maison.rel(j,shell.dossier.path)!=e.ou) taper("cd ~/terrain_terminagotchi/${e.ou}")
                val cmd=when(cle) {
                    "sm10.1" -> "machines monte $choix"
                    "sm10.3" -> "machines drapeau $drapeau"
                    else -> e.cmd
                }
                if(cle !in lectures) {
                    val avant=bilan()
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    annuler(cmd)
                    annulations++
                    check(avant==bilan()) {"annulation $cmd"}
                }
                when(cle) {
                    "sm7.0","sm9.1","sm9.4" -> erreur("machines panne")
                    "sm9.5" -> alterer(cmd)
                    "sm9.7" -> { erreur(extraire); alterer(verifier) }
                    "sm9.8" -> alterer(extraire)
                    "sm10.0" -> erreur("machines demarre")
                    "sm10.1" -> {
                        erreur("machines monte P3 C1 M2 S1 G0 A1")
                        erreur("machines monte P1 P1 M1 S1 G0 A1")
                    }
                    "sm10.2" -> erreur("machines drapeau $drapeau")
                    "sm10.3" -> erreur("machines drapeau $faux")
                }
                val texte=if(cle in lectures) taper(cmd).trimEnd() else corps(sim(cmd,e.cmd))
                effets(cle,texte)
                val avant=bilan()
                verifierReprise()
                reprises++
                garde()
                check(avant==bilan()) {"reprise $cle"}
                if(cle !in lectures && cle!="sm8.0") {
                    retablies++
                    println("OK P115 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==18 && retablies==17 && reprises==20)
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile machinerie")
            erreur("machines panne")
            erreur("machines demarre")
            erreur("machines drapeau $drapeau")
            verifierReprise()
            garde()
            copies(loin)
            check(bilan()==fin && Histoire.fini(j,"machinerie") && Machines.lire(j,"collection.txt")==original)
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it=="machinerie"}==1)
            check(Quetes.liste(q,"objets").count{it=="carte_mere_miniature"}==1 && Quetes.liste(q,"titres").count{it=="architecte_des_machines"}==1)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="machinerie" && a.optJSONArray(it)?.optString(0)=="chap"}==1)
        }
        println("OK P1.15 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, restauration fidèle, récompense unique")
    }
    parcoursMachines()
    fun debutSommet() {
        val initial=controles
        val lectures=setOf("som0.0","som0.1","som0.2","som1.1","som2.3")
        val salle=File(j.terrain,"sommet")
        val collection=Machines.lire(j,"collection.txt")
        val fragile=Sommet.script("fragile","sh")
        val strict=fragile.replaceFirst("\n","\nset -euo pipefail\n")
        val corrige=strict.replace("cp \$carnet coffre/","cp \"\$carnet\" coffre/")
        val bord="carnet de bord.txt"
        val brouillon="brouillon.000001"
        val ration=t("som.sc.ration")
        val sac=(1..3).joinToString("\n",postfix="\n"){"$ration $it"}
        val succes=t("som.sc.fragile.ok")
        val bivouac=Sommet.script("bivouac","sh")
        fun lire(nom:String)=Sommet.lire(j,nom) ?: error("sommet/$nom")
        fun bilan()=listOf(Sommet.documents(j).toMap(),Sommet.carnet(j),Sommet.brouillons(j).toList(),
            Sommet.fragileSet(j),Sommet.fragileGuillemets(j),Sommet.coffre(j),Sommet.sac(j),Sommet.propre(j),
            Histoire.faits(j).toList(),j.xp,j.total,j.etape)
        fun garde() {
            check(!salle.exists() || salle.listFiles()?.isEmpty()==true) {"documents sommet hors profil"}
            check(Histoire.fini(j,"machinerie") && Machines.lire(j,"collection.txt")==collection && SauvegardeSimulee.restauree(j))
            check(!Histoire.fini(j,"sommet") && "sommet" !in Histoire.ailes(j))
            val q=Quetes.q(j)
            check("piolet" !in Quetes.liste(q,"objets") && "maitre_du_sommet" !in Quetes.liste(q,"titres"))
            check(essais.get()==0 && Phare.actifs().isEmpty())
        }
        fun erreur(cmd:String) {
            val avant=bilan()
            suspendre(cmd)
            check(bilan()==avant) {"modification hors étape $cmd"}
        }
        fun effets(cle:String,texte:String) {
            when(cle) {
                "som0.0" -> check(Maison.rel(j,shell.dossier.path)=="sommet")
                "som0.1" -> check("refuge.txt" in texte && "fragile.sh" !in texte)
                "som0.2" -> check(texte==lire("refuge.txt").trimEnd() && texte==t("som.meuble.refuge").trimEnd())
                "som1.0" -> {
                    check(t("som.fragile.titre") in texte && Sommet.dansCarnet(j,"fragile"))
                    check(lire("fragile.sh")==fragile && lire(bord)==t("som.carnet_de_bord")+"\n")
                    check(!Sommet.fragileSet(j) && !Sommet.fragileGuillemets(j))
                }
                "som1.1" -> check(texte==fragile.trimEnd() && "cp \$carnet coffre/" in texte)
                "som1.2" -> check(listOf("cp","carnet","de","bord.txt",succes).all{it in texte})
                "som1.3" -> check(texte.lines().last()=="0")
                "som1.4" -> check(lire("fragile.sh")==strict && Sommet.fragileSet(j) && !Sommet.fragileGuillemets(j))
                "som1.5" -> check(texte.lines().last()=="1" && succes !in texte && lire("fragile.sh")==strict)
                "som1.6" -> check(lire("fragile.sh")==corrige && Sommet.fragileSet(j) && Sommet.fragileGuillemets(j))
                "som1.7" -> check("unbound variable" in texte && succes !in texte)
                "som1.8" -> check(succes in texte && bord in texte && Sommet.coffre(j))
                "som2.0" -> {
                    check(t("som.bivouac.titre") in texte && Sommet.dansCarnet(j,"bivouac"))
                    check(lire("sale.sh")==Sommet.script("sale","sh") && lire("bivouac.sh")==bivouac)
                    check(Sommet.brouillons(j).isEmpty() && !Sommet.sac(j))
                }
                "som2.1" -> check(t("som.sc.sale.panne") in texte && !Sommet.sac(j))
                "som2.2" -> check(texte==brouillon)
                "som2.3" -> check(texte==bivouac.trimEnd() && "trap " in texte && "getopts " in texte)
                "som2.4" -> check(t("som.sc.bivouac.ok")+" 3" in texte)
                "som2.5" -> check(texte.lines().last()=="1")
                "som2.6" -> check(t("som.sc.bivouac.usage","sh" to "sh") in texte)
                "som2.7" -> check(Sommet.propre(j) && Sommet.brouillons(j).isEmpty() &&
                    Sommet.lire(j,brouillon)==null && lire("bivouac.sh")==bivouac && lire("sale.sh")==Sommet.script("sale","sh"))
                else -> error(cle)
            }
            if(cle in "som1.0".."som1.7") check(!Sommet.coffre(j) && Sommet.lire(j,"coffre/$bord")==null)
            if(cle>="som1.8") check(Sommet.coffre(j) && lire("coffre/$bord")==lire(bord) && lire("fragile.sh")==corrige)
            if(cle in "som2.1".."som2.6") check(!Sommet.propre(j) && Sommet.brouillons(j)==listOf(brouillon) &&
                lire(brouillon)=="$ration 1\n")
            if(cle>="som2.4") check(Sommet.sac(j) && lire("sac.txt")==sac)
        }
        var annulations=0
        var reprises=0
        var retablies=0
        aile("sommet")
        erreur("sommet fragile")
        garde()
        val verrou=bilan()
        for(cmd in listOf("sh ../fragile.sh","sh fragile.sh ../carnet","sh fragile.sh \"../carnet de bord.txt\"",
            "sh sale.sh -x","sh bivouac.sh -n 300","sh bivouac.sh -n 3 > ../sac.txt",
            "sed -i '2i set -euo pipefail' ../fragile.sh","ls ../brouillon.*","rm ../brouillon.*",
            "rm brouillon.* sac.txt","rm -rf coffre","sh -c id","sommet fragile ../")) bloquer(cmd)
        check(bilan()==verrou)
        val ids=listOf("som0","som1","som2")
        for(id in ids) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                val cmd=e.cmd
                if(cle !in lectures) {
                    val avant=bilan()
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    annuler(cmd)
                    annulations++
                    check(avant==bilan()) {"annulation $cmd"}
                }
                when(cle) {
                    "som1.0" -> erreur("sh fragile.sh \"$bord\"")
                    "som1.2" -> erreur("echo \$?")
                    "som1.4" -> erreur("sh fragile.sh")
                    "som1.6" -> erreur("sh fragile.sh \"$bord\"")
                    "som2.0" -> erreur("sh sale.sh")
                    "som2.2","som2.6" -> erreur("rm brouillon.*")
                    "som2.4" -> erreur("sh bivouac.sh -x")
                    "som2.7" -> erreur("sh sale.sh")
                }
                val texte=if(cle in lectures) taper(cmd).trimEnd() else corps(sim(cmd))
                effets(cle,texte)
                val avant=bilan()
                verifierReprise()
                reprises++
                garde()
                check(bilan()==avant) {"reprise $cle"}
                if(cle !in lectures) {
                    retablies++
                    println("OK P116 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==15 && retablies==15 && reprises==20)
        val fin=bilan()
        repeat(2) {
            erreur("sommet fragile")
            erreur("sommet bivouac")
            erreur("rm brouillon.*")
            verifierReprise()
            garde()
            check(Histoire.leconId(j)=="som3" && j.etape==0 && bilan()==fin)
            check(ids.all{id->Histoire.faits(j).count{it==id}==1})
            check(listOf("fragile","bivouac").all{nom->Sommet.carnet(j).lines().count{it.startsWith("[$nom]")}==1})
        }
        println("OK P1.16 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, coffre et sac conservés, sans piolet")
    }
    debutSommet()
    fun inscriptionsSommet() {
        val initial=controles
        val gr=Histoire.graine(j)
        val salle=File(j.terrain,"sommet")
        val journal=Sommet.journalTexte(gr)
        val lignes=journal.removeSuffix("\n").lines()
        val date=Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}")
        val datees=lignes.count{date.find(it)?.range?.first==0}
        val dates=date.findAll(journal).map{it.value}.toSet().size
        val partout=lignes.count{"ALERTE" in it || "ERREUR" in it}
        val alertes=lignes.filter{date.find(it)?.range?.first==0 &&
            (it.drop(10).startsWith(" [ALERTE]") || it.drop(10).startsWith(" [ERREUR]"))}
        val fichierAlertes=alertes.joinToString("\n",postfix="\n")
        val affichage=alertes.joinToString("\n"){it.substring(8,10)+"/"+it.substring(5,7)+"/"+it.take(4)+it.drop(10)}
        val pierres=Sommet.eboulis(gr).mapKeys{"eboulis/"+it.key}
        val avecEspaces=pierres.keys.filter{' ' in it}
        val chemin=pierres.maxByOrNull{it.value.second}!!.key
        val lourde=chemin.substringAfterLast('/').removeSuffix(".txt")
        val autre=pierres.values.first{it.first!=lourde}.first
        val reponses=mapOf("som3.4" to "sommet dates $dates","som3.7" to "sommet alertes "+alertes.size,
            "som4.4" to "sommet lourd $lourde")
        val acquisAvant=Sommet.documents(j).filterKeys{it!="sommet/"+Sommet.CARNET}
        fun lire(nom:String)=Sommet.lire(j,nom) ?: error("sommet/$nom")
        fun bilan()=listOf(Sommet.documents(j).toMap(),Sommet.carnet(j),Histoire.faits(j).toList(),
            Histoire.leconId(j),j.xp,j.total,j.etape)
        fun garde() {
            check(!salle.exists() || salle.listFiles()?.isEmpty()==true) {"documents sommet hors profil"}
            check(Sommet.coffre(j) && Sommet.sac(j) && Sommet.propre(j))
            val docs=Sommet.documents(j)
            check(acquisAvant.all{(k,v)->docs[k]==v})
            check(!Histoire.fini(j,"sommet"))
            val q=Quetes.q(j)
            check("piolet" !in Quetes.liste(q,"objets") && "maitre_du_sommet" !in Quetes.liste(q,"titres"))
            check(essais.get()==0 && Phare.actifs().isEmpty())
        }
        fun pauseSommet(cmd:String):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && bilan()==avant) {"commande non neutre $cmd"}
            check(fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            return corps(r.texte)
        }
        fun poids():Map<String,Int> {
            val chemins=Sommet.documents(j).keys.filter{it.startsWith("sommet/eboulis/")}.map{it.removePrefix("sommet/")}
            check(chemins.size==10 && chemins.toSet()==pierres.keys)
            return chemins.associateWith{nom->
                val s=lire(nom)
                val (pierre,taille)=pierres.getValue(nom)
                check(s.startsWith(pierre+"\n") && s.endsWith("\n") && s.toByteArray().size==taille)
                s.toByteArray().size
            }
        }
        fun classement():List<String> {
            val tailles=poids()
            val total=tailles.values.sum()
            check(total==Sommet.totalEboulis(gr))
            return listOf("$total total")+tailles.entries.sortedByDescending{it.value}.take(5).map{(nom,n)->"$n $nom"}
        }
        val debut=lignes.take(5).joinToString("\n")
        fun effets(cle:String,texte:String) {
            check(lire("journal.log")==journal)
            if(cle<"som3.6") check(Sommet.lire(j,"alertes.txt")==null)
            else check(Sommet.alertesTxt(j) && lire("alertes.txt")==fichierAlertes)
            when(cle) {
                "som3.0" -> check(t("som.journal.titre") in texte && Sommet.dansCarnet(j,"journal"))
                "som3.1" -> check(texte==debut)
                "som3.2" -> check(texte==datees.toString())
                "som3.3" -> check(texte==dates.toString())
                "som3.4" -> check(Sommet.dansCarnet(j,"dates") && t("som.dates.ok","n" to dates,"lignes" to datees) in texte)
                "som3.5" -> check(texte==partout.toString())
                "som3.6" -> check(alertes.isNotEmpty() && alertes.size<=partout)
                "som3.7" -> check(Sommet.dansCarnet(j,"alertes") && t("som.alertes.ok","n" to alertes.size,"partout" to partout) in texte)
                "som3.8" -> check(texte==affichage && texte!=fichierAlertes.trimEnd())
                "som4.0" -> check(t("som.eboulis.titre") in texte && Sommet.dansCarnet(j,"eboulis") && poids().values.sorted()==Sommet.TAILLES)
                "som4.1" -> check(texte.lines().sorted()==pierres.keys.sorted())
                "som4.2" -> {
                    val lus=poids().filterKeys{it !in avecEspaces}
                    val diagnostic=if(langue=="fr") "introuvable" else "not found"
                    val erreurs=avecEspaces.flatMap{it.split(' ')}.map{"wc: $it — $diagnostic"}
                    val sorties=texte.lines()
                    check(sorties.filter{it.startsWith("wc: ")}.sorted()==erreurs.sorted())
                    check(lus.all{(nom,n)->"$n $nom" in sorties})
                    check(lus.values.sum().toString()+" total" in sorties && t("som.indice.zero") in texte)
                }
                "som4.3" -> check(texte.lines()==classement()) {"classement $texte"}
                "som4.4" -> check(Sommet.dansCarnet(j,"lourd") &&
                    t("som.lourd.ok","nom" to lourde,"taille" to poids().getValue(chemin)) in texte)
                "som4.5" -> check(texte=="pierres : "+poids().size)
                else -> error(cle)
            }
        }
        var annulations=0
        var reprises=0
        var retablies=0
        garde()
        check(Histoire.leconId(j)=="som3" && j.etape==0 && Maison.rel(j,shell.dossier.path)=="sommet")
        val verrou=bilan()
        for(cmd in listOf("head -5 ../journal.log","grep -cE 'ALERTE|ERREUR' ../journal.log",
            "find ../eboulis -type f","find / -type f","find eboulis -type f | xargs sh",
            "find eboulis -type f -print0 | xargs -0 rm","sommet lourd ../quartz","sommet dates 1; id",
            "sed -i 's/ERREUR/INFO/' journal.log","echo \"pierres : \$(find / -type f | wc -l)\"")) bloquer(cmd)
        check(bilan()==verrou)
        val ids=listOf("som3","som4")
        for(id in ids) {
            val etapes=Histoire.etapes(j,id)
            for((k,e) in etapes.withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                val cmd=reponses[cle] ?: e.cmd
                val avant=bilan()
                for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                annuler(cmd)
                annulations++
                check(avant==bilan()) {"annulation $cmd"}
                if(cle in reponses) check(t("som."+cmd.split(' ')[1]+".aide") in pauseSommet(e.cmd))
                when(cle) {
                    "som3.0" -> pauseSommet(etapes[1].cmd)
                    "som3.4" -> {
                        check(pauseSommet(etapes[1].cmd)==debut)
                        check(pauseSommet(etapes[2].cmd)==datees.toString())
                        check(pauseSommet(etapes[3].cmd)==dates.toString())
                        pauseSommet("sommet dates "+if(dates==1) 2 else 1)
                    }
                    "som3.7" -> {
                        check(pauseSommet(etapes[5].cmd)==partout.toString())
                        check(pauseSommet("wc -l alertes.txt").substringBefore(" ").toInt()==alertes.size)
                        pauseSommet("sommet alertes "+if(partout!=alertes.size) partout else alertes.size+1)
                    }
                    "som4.0" -> pauseSommet(etapes[1].cmd)
                    "som4.4" -> {
                        check(pauseSommet(etapes[1].cmd).lines().sorted()==pierres.keys.sorted())
                        check(pauseSommet(etapes[3].cmd).lines()==classement())
                        pauseSommet("sommet lourd $autre")
                    }
                }
                val texte=corps(sim(cmd,e.cmd))
                effets(cle,texte)
                val fait=bilan()
                verifierReprise()
                reprises++
                garde()
                check(bilan()==fait) {"reprise $cle"}
                retablies++
                println("OK P117 $langue $cle "+e.cmd)
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==15 && retablies==15 && reprises==15)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)=="som5" && j.etape==0)
            pauseSommet("sommet journal")
            pauseSommet("sommet eboulis")
            pauseSommet("find eboulis -type f")
            pauseSommet("sommet lourd $lourde")
            verifierReprise()
            garde()
            check(bilan()==fin && ids.all{id->Histoire.faits(j).count{it==id}==1})
            check(listOf("dates","alertes","lourd").all{nom->Sommet.carnet(j).lines().count{it.startsWith("[$nom]")}==1})
        }
        println("OK P1.17 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, journal intact, classement en octets, sans piolet")
    }
    inscriptionsSommet()
    fun diagnosticSommet() {
        val initial=controles
        val gr=Histoire.graine(j)
        val salle=File(j.terrain,"sommet")
        val avantSom5=Sommet.documents(j).filterKeys{it!="sommet/"+Sommet.CARNET}
        val casse=Sommet.script("casse","sh")
        val repare=casse.lines().mapIndexed{i,s->if(i==5) "$s; then" else s}.joinToString("\n")
        val boucle=Sommet.script("boucle","sh")
        val corrige=boucle.replace("totl=","total=")
        val cumul=t("som.sc.boucle.cumul")
        val etage=t("som.sc.casse.plus")
        val total=t("som.sc.total")
        val (cap,pas)=Sommet.mission(gr)
        val lieu=Sommet.lieu(gr,cap,pas)
        val autreLieu=if(lieu=="lac-gele") "pic-noir" else "lac-gele"
        val (autreCap,autrePas)=listOf("nord","sud","est","ouest").filter{it!=cap}
            .flatMap{c->(listOf(pas)+(1..9)).map{c to it}}.first{(c,p)->Sommet.lieu(gr,c,p)!=lieu}
        val boussole=Sommet.scriptBoussole(gr,"sh")
        val mission=t("som.boussole.texte","cap" to cap,"pas" to pas)
        val aide=Sommet.aideBoussole("sh")
        val reponses=mapOf("som5.2" to "sommet ligne 8","som5.7" to "sommet bug totl",
            "som6.2" to "sh boussole.sh -c $cap -p $pas","som6.3" to "sommet arrivee $lieu")
        fun lire(nom:String)=Sommet.lire(j,nom) ?: error("sommet/$nom")
        fun bilan()=listOf(Sommet.documents(j).toMap(),Sommet.carnet(j),Histoire.faits(j).toList(),
            Histoire.leconId(j),j.xp,j.total,j.etape)
        fun garde() {
            check(!salle.exists() || salle.listFiles()?.isEmpty()==true) {"documents sommet hors profil"}
            check(Sommet.coffre(j) && Sommet.sac(j) && Sommet.propre(j) && Sommet.alertesTxt(j))
            val docs=Sommet.documents(j)
            check(avantSom5.all{(k,v)->docs[k]==v} && docs.keys.none{it.startsWith("sommet/ctf/")})
            check(!Histoire.fini(j,"sommet"))
            val q=Quetes.q(j)
            check("piolet" !in Quetes.liste(q,"objets") && "maitre_du_sommet" !in Quetes.liste(q,"titres"))
            check(essais.get()==0 && Phare.actifs().isEmpty())
        }
        fun attente(cmd:String):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && bilan()==avant) {"commande non neutre $cmd"}
            check(fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            return corps(r.texte)
        }
        fun copieModifiee(nom:String,cmd:String) {
            val copie=Jeu(app)
            val original=lire(nom)
            Sommet.ecrire(copie,nom,original+"# variation de test\n")
            val terminal=Commandes(app,copie,{shell.dossier})
            val avant=copie.extra.toString()
            val fichier=Parties.fichierActif(app).readBytes()
            check(terminal.executer(cmd)!!.sansTour && copie.extra.toString()==avant) {"version modifiée $nom"}
            check(lire(nom)==original && fichier.contentEquals(Parties.fichierActif(app).readBytes()))
        }
        fun diagnostic(texte:String) {
            check("line 8" in texte && "fi" in texte && "$total 100" !in texte)
        }
        fun trace(texte:String) {
            val affectations=texte.lines().filter{it.startsWith("+ totl=")}
            check(affectations==listOf("+ totl=1200","+ totl=1850","+ totl=2400") && "$cumul 0" in texte)
        }
        fun effets(cle:String,texte:String) {
            val syntaxe=cle>="som5.3"
            val logique=cle>="som5.8"
            check(Sommet.casseOk(j)==syntaxe && lire("casse.sh")==if(syntaxe) repare else casse)
            check(Sommet.boucleOk(j)==logique && lire("boucle.sh")==if(logique) corrige else boucle)
            if(cle>="som6.0") check(lire("boussole.sh")==boussole && "$cap:$pas) lieu=$lieu ;;" in boussole)
            if(cle<"som6.2") check(Sommet.lire(j,"arrivee.txt")==null && !Sommet.arriveeOk(j))
            else check(lire("arrivee.txt")=="$lieu\n" && Sommet.arriveeOk(j))
            when(cle) {
                "som5.0" -> check(t("som.casse.titre") in texte && t("som.casse.texte") in texte && Sommet.dansCarnet(j,"casse"))
                "som5.1" -> diagnostic(texte)
                "som5.2" -> check(Sommet.dansCarnet(j,"ligne") && t("som.ligne.ok","ligne" to 6) in texte)
                "som5.3" -> check(lire("casse.sh").lines()[5].endsWith("; then"))
                "som5.4" -> check(texte.lines()==listOf("$etage 3","$etage 4","$total 100"))
                "som5.5" -> check(texte=="$cumul 0")
                "som5.6" -> trace(texte)
                "som5.7" -> check(Sommet.dansCarnet(j,"bug") && t("som.bug.ok","juste" to 5450) in texte)
                "som5.8" -> check(texte.lines().last()=="$cumul 5450")
                "som5.9" -> check(t("som.strace.titre") in texte && t("som.strace.texte") in texte && Sommet.dansCarnet(j,"strace"))
                "som6.0" -> check(t("som.boussole.titre") in texte && mission in texte && t("som.sections.texte") in texte &&
                    Sommet.dernier(j,"boussole")=="[boussole] $cap $pas $lieu pose (ok)")
                "som6.1" -> check(texte==aide && "-c CAP" in texte && "-p PAS" in texte && "--help" in texte)
                "som6.2" -> check(t("som.sc.boussole.arrive")+" "+lieu in texte)
                "som6.3" -> check(Sommet.dansCarnet(j,"arrivee") && t("som.arrivee.ok","lieu" to lieu) in texte)
                "som6.4" -> check("-o" in texte.replace("--only-matching","") && "--only-matching" in texte)
                else -> error(cle)
            }
        }
        var annulations=0
        var reprises=0
        var retablies=0
        garde()
        check(Histoire.leconId(j)=="som5" && j.etape==0 && Maison.rel(j,shell.dossier.path)=="sommet")
        val verrou=bilan()
        for(cmd in listOf("sh -n ../casse.sh","sh -x ../boucle.sh","sh -n casse.sh && sh ../casse.sh",
            "sed -i '6s/\$/; then/' ../casse.sh","strace sh boucle.sh","sommet strace sh boucle.sh",
            "sh boussole.sh -c ../nord -p 4","sh ../boussole.sh --help","sommet arrivee ../lac-gele",
            "grep --help | sh","grep --help | grep -- '-o' > ../aide")) bloquer(cmd)
        check(bilan()==verrou)
        val ids=listOf("som5","som6")
        for(id in ids) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                val cmd=reponses[cle] ?: e.cmd
                val avant=bilan()
                for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                annuler(cmd)
                annulations++
                check(avant==bilan()) {"annulation $cmd"}
                when(cle) {
                    "som5.0" -> attente("sh -n casse.sh")
                    "som5.1" -> copieModifiee("casse.sh",cmd)
                    "som5.6" -> copieModifiee("boucle.sh",cmd)
                    "som5.2" -> {
                        diagnostic(attente("sh -n casse.sh"))
                        check(t("som.ligne.aide") in attente(e.cmd))
                        check(t("som.indice.rep.ligne") in attente("sommet ligne 3"))
                    }
                    "som5.3" -> attente("sh -n casse.sh && sh casse.sh")
                    "som5.7" -> {
                        check(attente("sh boucle.sh")=="$cumul 0")
                        trace(attente("sh -x boucle.sh"))
                        check(t("som.bug.aide") in attente(e.cmd))
                        check(t("som.indice.rep.bug") in attente("sommet bug total"))
                    }
                    "som6.0" -> attente("sh boussole.sh --help")
                    "som6.2" -> {
                        copieModifiee("boussole.sh",cmd)
                        check(mission in attente("sommet boussole") && attente("sh boussole.sh --help")==aide)
                        check(attente(e.cmd)==aide && t("som.indice.rep.arrivee") in attente("sh boussole.sh -c $autreCap -p $autrePas"))
                        check(Sommet.lire(j,"arrivee.txt")==null)
                    }
                    "som6.3" -> {
                        check(t("som.arrivee.aide") in attente(e.cmd))
                        check(t("som.indice.rep.arrivee") in attente("sommet arrivee $autreLieu"))
                    }
                }
                val texte=corps(sim(cmd,e.cmd))
                effets(cle,texte)
                val fait=bilan()
                verifierReprise()
                reprises++
                garde()
                check(bilan()==fait) {"reprise $cle"}
                retablies++
                println("OK P118 $langue $cle "+e.cmd)
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==15 && retablies==15 && reprises==15)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)=="som7" && j.etape==0)
            attente("sommet casse")
            attente("sh -x boucle.sh")
            attente("sommet boussole")
            attente("sommet arrivee $lieu")
            verifierReprise()
            garde()
            check(bilan()==fin && ids.all{id->Histoire.faits(j).count{it==id}==1})
            check(listOf("ligne","bug","boussole","arrivee").all{nom->Sommet.carnet(j).lines().count{it.startsWith("[$nom]")}==1})
        }
        println("OK P1.18 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, deux corrections et arrivée conservées, sans piolet")
    }
    diagnosticSommet()
    fun finalSommet() {
        val initial=controles
        val gr=Histoire.graine(j)
        val salle=File(j.terrain,"sommet")
        val avantSom7=Sommet.documents(j).filterKeys{it!="sommet/"+Sommet.CARNET}
        val fichiers=Sommet.fichiersCtf(gr,"sh")
        val sortie="ctf/porte_ouverte.txt"
        val aide=t("som.sc.porte.usage","sh" to "sh")+"\n"+t("som.sc.porte.cle")
        val exploit="sommet.trois_mondes"
        val etapes=Histoire.etapes(j,"som7")
        val fragments=mutableListOf<String>()
        fun drapeau()="TG{"+fragments.joinToString("-")+"}"
        fun recompense()=Recompenses.etat(j).getJSONObject("exploits").has(exploit)
        fun faveurs():Int {
            val a=Recompenses.etat(j).getJSONArray("faveurs")
            return (0 until a.length()).count{a.getJSONObject(it).optString("exploit")==exploit}
        }
        fun bilan()=listOf(Sommet.documents(j).toMap(),Sommet.carnet(j),Histoire.faits(j).toList(),
            Histoire.leconId(j),j.xp,j.total,j.etape,recompense(),faveurs())
        fun garde(fini:Boolean) {
            check(!salle.exists() || salle.listFiles()?.isEmpty()==true) {"documents sommet hors profil"}
            check(Sommet.coffre(j) && Sommet.sac(j) && Sommet.propre(j) && Sommet.alertesTxt(j))
            check(Sommet.casseOk(j) && Sommet.boucleOk(j) && Sommet.arriveeOk(j))
            val docs=Sommet.documents(j)
            check(avantSom7.all{(k,v)->docs[k]==v})
            val nombre=if(fini) 1 else 0
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.fini(j,"sommet")==fini && Histoire.ailes(j).count{it=="sommet"}==nombre)
            check(Histoire.faits(j).count{it=="som7"}==nombre)
            check(Quetes.liste(q,"objets").count{it=="piolet"}==nombre && Quetes.liste(q,"titres").count{it=="maitre_du_sommet"}==nombre)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="sommet" && a.optJSONArray(it)?.optString(0)=="chap"}==nombre)
            check(essais.get()==0 && Phare.actifs().isEmpty())
        }
        fun attente(cmd:String):String {
            val avant=bilan()
            val profil=Sommet.etat(j).toString()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && bilan()==avant && Sommet.etat(j).toString()==profil) {"commande non neutre $cmd"}
            check(fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            return corps(r.texte)
        }
        fun verifierFichiers(k:Int) {
            val docs=Sommet.documents(j).filterKeys{it.startsWith("sommet/ctf/")}.mapKeys{it.key.removePrefix("sommet/")}
            val attendus=fichiers.toMutableMap()
            if(k>=4) attendus[sortie]="fragment3="+fragments[2]+"\n"
            check(docs==attendus) {"contenu de la porte à som7.$k"}
            check(recompense()==(k>=5) && Sommet.dansCarnet(j,"drapeau")==recompense())
            check(faveurs()==if(k>=5) 1 else 0)
        }
        fun fragment(n:Int,texte:String) {
            val prefixe="fragment$n="
            check(texte.startsWith(prefixe))
            val mot=texte.removePrefix(prefixe)
            check(mot.matches(Regex("[a-z]+")) && mot !in fragments && fragments.size==n-1)
            fragments.add(mot)
            check(mot==Sommet.fragments(gr)[n-1])
        }
        val ancienRecord=Sommet.etat(j).opt("record_ctf")?.toString()
        var defis=listOf<String>()
        fun acquisProfil(k:Int) {
            val profil=Sommet.etat(j)
            check(profil.opt("record_ctf")?.toString()==ancienRecord)
            if(k>=5) check(profil.getInt("record_ctf_actions")==6)
            if(k>=6) {
                val liste=profil.getJSONArray("defi_local")
                check((0 until liste.length()).map{liste.getString(it)}==defis)
            }
        }
        fun effets(k:Int,texte:String) {
            when(k) {
                0 -> check(t("som.ctf.titre") in texte)
                1 -> {
                    val registre=fichiers.getValue("ctf/registre.log")
                    check(Regex("fragment1=[a-z]+").findAll(registre).single().value==texte)
                    fragment(1,texte)
                }
                2 -> {
                    val cache=fichiers.keys.single{it.endsWith(".frag")}
                    check(' ' in cache && fichiers.getValue(cache)==texte+"\n")
                    fragment(2,texte)
                }
                3 -> check(texte==aide)
                4 -> {
                    fragment(3,texte)
                    check(Sommet.lire(j,sortie)==texte+"\n" && drapeau()==Sommet.drapeau(gr))
                }
                5 -> check(t("som.drapeau.ok","drapeau" to drapeau()) in texte)
                6 -> {
                    val liste=Sommet.etat(j).getJSONArray("defi_local")
                    defis=(0 until liste.length()).map{liste.getString(it)}
                    check(defis.size==3 && defis.distinct()==defis)
                    check((if(langue=="fr") "Défi local" else "Local challenge") in texte)
                    for((i,typ) in defis.withIndex()) {
                        check(Entrainement.typePossible(j,typ))
                        val ligne=texte.lines().single{it.trimStart().startsWith((i+1).toString()+". ")}
                        check(t("ent.type.$typ.titre") in ligne)
                    }
                }
                7 -> check(texte==Entrainement.ecranGrades().trimEnd() && t("ent.grades.titre") in texte)
                8 -> check(t("som.records.titre") in texte && "6 actions" in texte)
                else -> error(k)
            }
            verifierFichiers(k)
            acquisProfil(k)
        }
        var annulations=0
        var reprises=0
        var retablies=0
        garde(false)
        check(Histoire.leconId(j)=="som7" && j.etape==0 && Maison.rel(j,shell.dossier.path)=="sommet")
        check(!recompense() && !Sommet.dansCarnet(j,"drapeau") && avantSom7.keys.none{it.startsWith("sommet/ctf/")})
        val verrou=bilan()
        for(cmd in listOf("grep -oE 'fragment1=[a-z]+' ../registre.log","find ../ctf -name '*.frag' -print0 | xargs -0 cat",
            "find ctf -name '*.frag' -print0 | xargs -0 sh","sh ../ctf/porte.sh --help","sh ctf/porte.sh -k ../mot",
            "sh ctf/porte.sh -k mot > ../porte_ouverte.txt","sommet drapeau ../abc","sommet ctf ../","badges grades ../")) bloquer(cmd)
        check(bilan()==verrou)
        for((k,e) in etapes.withIndex()) {
            val cle="som7.$k"
            check(Histoire.leconId(j)=="som7" && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
            val cmd=when(k) {
                4 -> "sh ctf/porte.sh -k "+fragments.first()
                5 -> "sommet drapeau "+drapeau()
                else -> e.cmd
            }
            val avant=bilan()
            for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
            annuler(cmd)
            annulations++
            check(avant==bilan()) {"annulation $cmd"}
            when(k) {
                0 -> attente(etapes[1].cmd)
                1 -> attente("sommet records")
                4 -> {
                    check(attente(etapes[1].cmd)=="fragment1="+fragments[0])
                    check(attente(etapes[2].cmd)=="fragment2="+fragments[1])
                    check(attente(etapes[3].cmd)==aide)
                    check(t("som.sc.porte.non") in attente("sh ctf/porte.sh -k "+fragments[1]))
                    check(Sommet.lire(j,sortie)==null)
                }
                5 -> {
                    check(attente(etapes[1].cmd)=="fragment1="+fragments[0])
                    attente("sh ctf/porte.sh -k "+fragments.first())
                    val faux=listOf(fragments[1],fragments[0],fragments[2]).joinToString("-")
                    attente("sommet drapeau TG{$faux}")
                    check(!recompense() && !Sommet.dansCarnet(j,"drapeau"))
                }
                6 -> attente("sommet drapeau "+drapeau())
            }
            val texte=corps(sim(cmd,e.cmd))
            effets(k,texte)
            val fait=bilan()
            verifierReprise()
            reprises++
            garde(k==8)
            verifierFichiers(k)
            acquisProfil(k)
            check(bilan()==fait) {"reprise $cle"}
            retablies++
            println("OK P119 $langue $cle "+e.cmd)
        }
        acquis("som7")
        check(annulations==9 && retablies==9 && reprises==9)
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile sommet")
            attente("sommet ctf")
            attente("sh ctf/porte.sh -k "+fragments.first())
            attente("sommet drapeau "+drapeau())
            attente("sommet records")
            verifierReprise()
            garde(true)
            verifierFichiers(8)
            acquisProfil(8)
            check(bilan()==fin && Sommet.IDS.all{id->Histoire.faits(j).count{it==id}==1})
            check(Sommet.carnet(j).lines().count{it.startsWith("[drapeau]")}==1)
        }
        println("OK P1.19 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, 6 actions, 3 défis locaux, piolet unique")
    }
    finalSommet()
    fun parcoursTourTelephone() {
        val initial=controles
        val lectures=setOf("tour0.0","tour0.2","tour1.0")
        val chapitres=linkedMapOf("tour" to listOf("tour0","tour1"),
            "telephone" to listOf("telephone0","telephone1","telephone2"))
        val competences=mapOf("tour0" to "Radar","tour1" to "Facteur","telephone0" to "Télécommande",
            "telephone1" to "Portier","telephone2" to "Messager")
        val effets=mapOf(
            "tour0.1" to ("ping" to 3),"tour1.1" to ("web" to "example.com"),
            "telephone0.0" to ("lampe" to true),"telephone0.1" to ("lampe" to false),
            "telephone0.2" to ("vibration" to 300),"telephone0.3" to ("batterie" to 75),
            "telephone1.0" to ("applis" to "Atlas, Radio, Parametres"),"telephone1.1" to ("ouvre" to "Parametres"),
            "telephone1.2" to ("web" to "wikipedia.org"),"telephone1.3" to ("carte" to "Tour Eiffel"),
            "telephone2.0" to ("dis" to "bonjour"),"telephone2.1" to ("partage" to "coucou"),
            "telephone2.2" to ("sms" to "Pixou • coucou"))
        val attendus=linkedMapOf<String,Any>()
        val ping="ping -c 3 example.com"
        val sms="sms Pixou coucou"
        val acquisSommet=Sommet.documents(j).toMap()
        fun robot()=Atelier.etat(j).let{Triple(it.optBoolean("lampe"),it.optInt("vibration"),it.optInt("batterie"))}
        val acquisRobot=robot()
        fun etat()=j.extra.optJSONObject("tourSimulee")
        fun bilan()=listOf(effets.values.map{etat()?.opt(it.first)},Histoire.leconId(j),j.xp,j.total,j.etape,j.skills.toList(),
            Histoire.faits(j).toList(),Histoire.ailes(j).toList(),robot())
        fun garde() {
            check(essais.get()==0 && Phare.actifs().isEmpty())
            check(acquisRobot==robot() && Histoire.fini(j,"robots"))
            check(Histoire.fini(j,"sommet") && Sommet.documents(j)==acquisSommet)
            for((nom,valeur) in attendus) check(etat()?.opt(nom)==valeur) {"$nom attendu $valeur, obtenu "+etat()?.opt(nom)}
        }
        fun gains(chap:String,n:Int) {
            val objet=if(chap=="tour") "telescope" else "antenne"
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Histoire.ailes(j).count{it==chap}==n)
            check(Quetes.liste(q,"objets").count{it==objet}==n)
            if(chap=="tour") check(Quetes.liste(q,"titres").count{it=="astronome"}==n)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)==chap && a.optJSONArray(it)?.optString(0)=="chap"}==n)
        }
        fun sortie(cle:String,texte:String) {
            when(cle) {
                "tour0.0" -> check(Maison.rel(j,shell.dossier.path)=="tour")
                "tour0.1" -> {
                    val sequences=texte.lines().filter{"seq=" in it}
                    check(sequences.size==3 && sequences.withIndex().all{(i,l)->"seq="+(i+1) in l})
                    check(Regex("(^|[^0-9])0%").containsMatchIn(texte))
                }
                "tour0.2" -> check(texte.substringAfterLast('\n').trim().split(Regex("\\s+"))==listOf("lo","127.0.0.1"))
                "tour1.0" -> check(texte=="terminaworld")
                "telephone0.0" -> check("ON" in texte)
                "telephone0.1" -> check("OFF" in texte)
                "telephone0.2" -> check("300 ms" in texte)
                "telephone0.3" -> check("75%" in texte)
                else -> check(effets.getValue(cle).second.toString() in texte) {"$cle : $texte"}
            }
        }
        fun horsTour(cmd:String,cle:String?=null) {
            val avant=bilan()
            val profil=etat()?.toString()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.aller==null && !r.carte && !r.sonMenu && r.saut==0)
            if(cle==null) check(r.sansTour && r.texte.startsWith("🔒")) {"attendu verrou $cmd : "+r.texte}
            else {
                check(r.sansTour && r.texte.startsWith("Simulation • Termina\n")) {"relecture $cmd : "+r.texte}
                check(corps(r.texte).startsWith(if(langue=="fr") "Relecture · " else "Replay · "))
                sortie(cle,corps(r.texte))
            }
            check(avant==bilan() && profil==etat()?.toString() && fichier.contentEquals(Parties.fichierActif(app).readBytes())) {"mutation $cmd"}
            garde()
        }
        var annulations=0
        var reprises=0
        var retablies=0
        garde()
        gains("tour",0)
        gains("telephone",0)
        val verrou=bilan()
        for(cmd in listOf("ping -c 3 example.invalid","ping -c 4 example.com","ping -c 3 192.0.2.1",
            "web example.invalid","web https://example.com","web wikipedia.org/wiki","web file:///etc/hosts",
            "lampe 1","vibre 301","batterie /sys","applis -a","ouvre navigateur","ouvre ../parametres",
            "carte autre lieu","dis autre chose","partage autre","sms Pixou autre","sms 000 coucou",
            "appelle 000","sh -c id","am start","getprop ro.serialno")) bloquer(cmd)
        check(bilan()==verrou)
        for((chap,ids) in chapitres) {
            aile(chap)
            if(chap=="telephone") {
                horsTour("lampe on")
                taper("cd ~/terrain_terminagotchi/jardin")
                check(Maison.rel(j,shell.dossier.path)=="jardin")
                horsTour("web example.com")
            }
            var precedent:Pair<String,String>?=null
            for(id in ids) {
                for((k,e) in Histoire.etapes(j,id).withIndex()) {
                    val cle="$id.$k"
                    val cmd=e.cmd
                    check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                    if(cle=="telephone2.2") check(cmd==sms)
                    if(cle !in lectures) {
                        val avant=bilan()
                        for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                        annuler(cmd)
                        annulations++
                        check(avant==bilan()) {"annulation $cmd"}
                    }
                    when(cle) {
                        "tour0.1" -> horsTour("lampe on")
                        "telephone0.0" -> horsTour("lampe off")
                        "telephone0.2" -> horsTour("lampe on","telephone0.0")
                    }
                    precedent?.let{(commande,etape)->horsTour(commande,etape)}
                    val texte=if(cle in lectures) taper(cmd).trimEnd() else corps(sim(cmd,e.cmd))
                    if(cle !in lectures) check(texte.startsWith(if(langue=="fr") "Exercice · " else "Exercise · "))
                    if(cle=="telephone2.1") check((if(langue=="fr") "Aperçu privé" else "Private preview") in texte)
                    if(cle=="telephone2.2") check((if(langue=="fr") "Brouillon" else "Draft") in texte)
                    sortie(cle,texte)
                    effets[cle]?.let{(nom,valeur)->attendus[nom]=valeur}
                    val fait=bilan()
                    verifierReprise()
                    reprises++
                    garde()
                    check(bilan()==fait) {"reprise $cle"}
                    if(cle !in lectures) {
                        precedent=cmd to cle
                        retablies++
                        println("OK P120 $langue $cle "+e.cmd)
                    }
                }
                acquis(id)
                check(Histoire.faits(j).count{it==id}==1 && j.skills.count{it==competences.getValue(id)}==1)
                gains(chap,if(id==ids.last()) 1 else 0)
            }
            val fin=bilan()
            repeat(2) {
                commandes.executer("aile $chap")
                if(chap=="tour") {
                    horsTour(ping)
                    horsTour("web example.com")
                } else {
                    horsTour("lampe on")
                    horsTour("web wikipedia.org")
                    horsTour(sms)
                }
                verifierReprise()
                garde()
                gains(chap,1)
                check(bilan()==fin)
            }
        }
        gains("tour",1)
        check(annulations==13 && retablies==13 && reprises==16)
        println("OK P1.20 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, télescope et antenne uniques")
    }
    parcoursTourTelephone()
    fun debutCrypte() {
        val initial=controles
        val salle=File(j.terrain,"crypte")
        val regle=t("cr.meuble.regle","nom" to j.nom).trimEnd()
        val cartes=Crypte.donnees().getJSONArray("messages")
        val codes=(0 until cartes.length()).associate { i->
            val carte=cartes.getJSONObject(i)
            carte.getInt("n") to carte.getString("code")
        }
        check(codes==mapOf(1 to "base64",2 to "hex",3 to "base64",4 to "rot13",5 to "hex"))
        val originaux=codes.keys.associateWith{n->Crypte.messageCode(n,t("cr.msg.$n"))}
        val bonjour=java.util.Base64.getEncoder().encodeToString("bonjour\n".toByteArray(Charsets.UTF_8))
        check(bonjour=="Ym9uam91cgo=")
        val attendus=listOf(bonjour,t("cr.msg.1"),t("cr.msg.2"))
        val modeles=Histoire.etapes(j,"cr1").map{it.cmd}
        check(modeles.size==4)
        fun docs()=DocumentsJeu.documents(j).filterKeys{it.startsWith("crypte/")}
        fun bilan()=listOf(docs(),Crypte.carnet(j),Histoire.leconId(j),Histoire.faits(j).toList(),
            Histoire.ailes(j).toList(),j.xp,j.total,j.etape,j.skills.toList())
        fun garde(fin:Boolean) {
            check(!salle.exists() || salle.walkTopDown().none{it.isFile}) {"fichier physique dans la Crypte"}
            check(essais.get()==0 && Phare.actifs().isEmpty())
            val d=docs()
            check(d["crypte/regle_du_sphinx.txt"]?.trimEnd()==regle)
            for((n,texte) in originaux) check(d["crypte/messages/message_$n.txt"]==texte) {"carte $n modifiée"}
            val marques=Crypte.carnet(j).lines().filter{it.startsWith("[demasque]")}
            check(marques==if(fin) listOf("[demasque] 5 (ok)") else emptyList<String>())
            check(!Histoire.fini(j,"crypte") && "cr2" !in Histoire.faits(j))
            val q=Quetes.q(j)
            check("sceau_miniature" !in Quetes.liste(q,"objets") && "sphinx_de_la_crypte" !in Quetes.liste(q,"titres"))
            val a=q.getJSONArray("souvenirs")
            check((0 until a.length()).none{a.optJSONArray(it)?.optString(1)=="crypte" && a.optJSONArray(it)?.optString(0)=="chap"})
        }
        fun pauseCrypte(cmd:String,attendu:String?=null) {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && r.aller==null && !r.carte && !r.sonMenu) {"hors tour $cmd"}
            if(attendu!=null) check(corps(r.texte)==attendu) {"relecture $cmd"}
            check(avant==bilan() && fichier.contentEquals(Parties.fichierActif(app).readBytes())) {"mutation $cmd"}
        }
        fun verifierCartes(texte:String) {
            check(t("cr.demasque.titre") in texte && t("cr.demasque.morale") in texte)
            val lignes=texte.lines().map{it.trim()}
            check(lignes.count{it.startsWith("→ ")}==5)
            for((n,code) in codes) {
                val attendu=t("cr.msg.$n").let{if(code=="rot13") Crypte.asciiBas(it) else it}
                val source=originaux.getValue(n).trimEnd()
                val extrait=source.take(28)+if(source.length>28) "…" else ""
                val i=lignes.indexOfFirst{it.startsWith("$n. ")}
                check(i>=0 && code in lignes[i] && extrait in lignes[i] && lignes.getOrNull(i+1)=="→ $attendu") {"carte $n"}
            }
        }
        var annulations=0
        var reprises=0
        var retablies=0
        aile("crypte")
        check(Histoire.leconId(j)=="cr0" && j.etape==0)
        pauseCrypte(modeles.last())
        val verrou=bilan()
        for(cmd in listOf("echo bonjour | base64 | sh","echo autre | base64","base64 -d ../messages/message_1.txt",
            "base64 -d messages/message_1.txt > ../sortie","base64 -d messages/message_3.txt",
            "xxd -r -p ../messages/message_2.txt","xxd -r -p messages/message_5.txt","crypte demasque ../")) bloquer(cmd)
        check(verrou==bilan())
        for(id in listOf("cr0","cr1")) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                val cmd=e.cmd
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(id=="cr0") {
                    val texte=taper(cmd).trimEnd()
                    when(k) {
                        0 -> {
                            check(shell.dossier==salle && !salle.exists())
                            val avant=bilan()
                            for(x in listOf("touch regle_du_sphinx.txt","mkdir local","cat carnet.txt",
                                "cat messages/message_6.txt","touch messages/message_1.txt","cd messages/inconnu")) {
                                shell.executer(x)
                                check(shell.code==126 && shell.dossier==salle) {x}
                                controles++
                            }
                            check(avant==bilan() && !salle.exists())
                            val onglets=Onglets({shell})
                            val reprise=Onglets({Shell(j.home).also { it.documentsJeu={DocumentsJeu.documents(j)} }})
                            check(reprise.reprendre(onglets.etat(),j.home) && reprise.actif.shell.dossier==salle)
                            check(reprise.actif.shell.executer("ls messages").lines()==(1..5).map{"message_$it.txt"})
                        }
                        1 -> check("regle_du_sphinx.txt" in texte && "messages" in texte)
                        2 -> check(texte==regle && j.nom in texte)
                        else -> error(cle)
                    }
                } else {
                    val avant=bilan()
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    annuler(cmd)
                    annulations++
                    check(avant==bilan()) {"annulation $cmd"}
                    check(!Shell.exercice(cmd))
                    if(k<3) pauseCrypte(modeles.last())
                    for(i in 0 until k) pauseCrypte(modeles[i],attendus[i])
                    val texte=corps(sim(cmd,e.cmd))
                    if(k==3) verifierCartes(texte) else check(texte==attendus[k]) {"sortie $cle"}
                }
                val fait=bilan()
                verifierReprise()
                reprises++
                garde(cle=="cr1.3")
                check(fait==bilan()) {"reprise $cle"}
                if(id=="cr1") {
                    retablies++
                    println("OK P121 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==4 && reprises==7 && retablies==4)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)=="cr2" && j.etape==0)
            pauseCrypte(modeles.last())
            verifierReprise()
            garde(true)
            check(bilan()==fin && Histoire.faits(j).count{it=="cr1"}==1)
        }
        println("OK P1.21 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, cinq cartes intactes, arrêt avant cr2")
    }
    debutCrypte()
    fun lettresCitadelle() {
        val initial=controles
        val gr=Histoire.graine(j)
        val cit=File(j.terrain,"citadelle")
        val noms=listOf("lettre.txt","lettre.enc","vraie_lettre.txt","lettre_du_facteur.txt")
        val origine=t("cit.meuble.lettre","nom" to j.nom).trimEnd()
        val vraie=t("cit.meuble.vraie_lettre").trimEnd()
        val fausse=t("cit.meuble.fausse_lettre","lien" to Citadelle.donnees().optString("lien_faux")).trimEnd()
        val moins=vraie.lines().filter{it !in fausse.lines()}.map{"< $it"}
        val plus=fausse.lines().filter{it !in vraie.lines()}.map{"> $it"}
        val indices=Citadelle.bonsIndices(gr)
        val cartes=Citadelle.facteur(gr)
        val phrase="citadelle facteur"
        val solution=phrase+" "+indices.reversed().joinToString(" ")
        val marque="[facteur] "+indices.joinToString(" ")+" (ok)"
        val autre=cartes.first{!it.third}.first
        val mauvais=phrase+" "+(indices.take(2)+autre).joinToString(" ")
        val doublon=phrase+" "+(indices.take(2)+indices.first()).joinToString(" ")
        val coffre=Histoire.etapes(j,"cit10").map{it.cmd}
        val courrier=Histoire.etapes(j,"cit11").map{it.cmd}
        check(cartes.size==6 && indices.size==3 && indices==cartes.filter{it.third}.map{it.first})
        fun docs()=CitadelleSimulee.documents(j)
        fun bilan()=listOf(docs().toMap(),Citadelle.carnet(j),Histoire.leconId(j),Histoire.faits(j).toList(),
            Histoire.ailes(j).toList(),j.xp,j.total,j.etape,j.skills.toList())
        fun cache(texte:String) {
            check("🔒" in texte && origine.lines().none{it.isNotBlank() && it in texte})
        }
        fun garde(scelle:Boolean,fin:Boolean) {
            check(essais.get()==0 && Phare.actifs().isEmpty())
            check(noms.none{File(cit,it).exists()})
            check(CitadelleSimulee.tourConfiee(j) && CitadelleSimulee.nettoyee(j) && CitadelleSimulee.intrusTrouve(j))
            val d=docs()
            check(d["citadelle/lettre.txt"]?.trimEnd()==origine)
            check(d["citadelle/vraie_lettre.txt"]?.trimEnd()==vraie && d["citadelle/lettre_du_facteur.txt"]?.trimEnd()==fausse)
            val verrou=d["citadelle/lettre.enc"]
            if(scelle) cache(checkNotNull(verrou)) else check(verrou==null)
            val notes=Citadelle.carnet(j).lines().filter{it.startsWith("[facteur]")}
            check(notes==if(fin) listOf(marque) else emptyList<String>())
            check(!Histoire.fini(j,"citadelle") && "cit12" !in Histoire.faits(j))
            val q=Quetes.q(j)
            check("bouclier_miniature" !in Quetes.liste(q,"objets") && "gardien_de_la_citadelle" !in Quetes.liste(q,"titres"))
        }
        fun pauseLettre(cmd:String):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val r=commandes.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && r.aller==null && !r.carte && !r.sonMenu) {"hors tour $cmd"}
            check(avant==bilan() && fichier.contentEquals(Parties.fichierActif(app).readBytes())) {"mutation $cmd"}
            return corps(r.texte)
        }
        fun verifierDiff(texte:String) {
            check(moins.size==2 && plus.size==2)
            check(texte.lines().filter{it.startsWith("< ") || it.startsWith("> ")}==moins+plus)
        }
        fun verifierQuestions(texte:String) {
            check(t("cit.facteur.titre") in texte)
            for((n,nom,_) in cartes) check("$n. "+t("cit.facteur.$nom") in texte)
        }
        fun lectureInterdite() {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            check(commandes.executer("cat lettre.enc")==null)
            val texte=shell.executer("cat lettre.enc")
            check(shell.code==126 && origine !in texte && texte.isNotBlank())
            check(avant==bilan() && fichier.contentEquals(Parties.fichierActif(app).readBytes()))
        }
        var annulations=0
        var reprises=0
        var retablies=0
        aile("citadelle")
        check(Histoire.leconId(j)=="cit10" && j.etape==0)
        pauseLettre(coffre[1])
        taper("cd ~/terrain_terminagotchi/citadelle")
        check(Maison.rel(j,shell.dossier.path)=="citadelle")
        garde(false,false)
        val verrou=bilan()
        for(cmd in listOf(coffre[1].replace("lettre.txt","../lettre.txt"),coffre[1].replace("lettre.enc","../lettre.enc"),
            coffre[3].replace("lettre.enc","../lettre.enc"),
            coffre[3].substringBefore("pass:")+"pass:autre-exemple",
            "citadelle facteur 0 1 2","citadelle facteur 4 5 7","diff ../vraie_lettre.txt lettre_du_facteur.txt",
            "curl -s http://example.invalid/courrier","curl -s http://localhost:8042/courrier/../",
            "citadelle facteur 1 2 3 4","citadelle facteur ../ 2 3")) bloquer(cmd)
        check(verrou==bilan())
        for(id in listOf("cit10","cit11")) {
            for((k,e) in Histoire.etapes(j,id).withIndex()) {
                val cle="$id.$k"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                val cmd=if(cle=="cit11.3") solution else e.cmd
                if(cle!="cit10.0") {
                    val avant=bilan()
                    for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                    annuler(cmd)
                    annulations++
                    check(avant==bilan()) {"annulation $cmd"}
                }
                when(cle) {
                    "cit10.0" -> pauseLettre(coffre[3])
                    "cit10.1" -> pauseLettre(coffre[2])
                    "cit10.2" -> {
                        lectureInterdite()
                        cache(pauseLettre(coffre[1]))
                        pauseLettre(coffre[3])
                    }
                    "cit10.3" -> {
                        lectureInterdite()
                        cache(pauseLettre(coffre[2]))
                    }
                    "cit11.0" -> pauseLettre(solution)
                    "cit11.3" -> {
                        verifierDiff(pauseLettre(courrier[0]))
                        check(t("cit.page.courrier") in pauseLettre(courrier[1]))
                        verifierQuestions(pauseLettre(courrier[2]))
                        check(t("cit.facteur.aide") in pauseLettre(e.cmd))
                        check((if(langue=="fr") "différents" else "different") in pauseLettre(doublon))
                        check(t("cit.indice.facteur") in pauseLettre(mauvais))
                    }
                }
                val texte=if(cle=="cit10.0") taper(cmd).trimEnd() else corps(sim(cmd,e.cmd))
                when(cle) {
                    "cit10.0","cit10.3" -> check(texte==origine)
                    "cit10.1","cit10.2" -> cache(texte)
                    "cit11.0" -> verifierDiff(texte)
                    "cit11.1" -> check(t("cit.page.courrier") in texte)
                    "cit11.2" -> verifierQuestions(texte)
                    "cit11.3" -> check(t("cit.facteur.ok") in texte)
                    else -> error(cle)
                }
                val fait=bilan()
                verifierReprise()
                reprises++
                garde(cle!="cit10.0",cle=="cit11.3")
                check(fait==bilan()) {"reprise $cle"}
                if(cle!="cit10.0") {
                    retablies++
                    println("OK P122 $langue $cle "+e.cmd)
                }
            }
            acquis(id)
            check(Histoire.faits(j).count{it==id}==1)
        }
        check(annulations==7 && reprises==8 && retablies==7)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)=="cit12" && j.etape==0)
            pauseLettre(solution)
            pauseLettre(coffre[1])
            verifierReprise()
            garde(true,true)
            check(bilan()==fin && Histoire.faits(j).count{it=="cit11"}==1)
        }
        println("OK P1.22 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, courrier fictif, arrêt avant cit12")
    }
    lettresCitadelle()
    fun lexiqueCitadelle() {
        val initial=controles
        val cit=File(j.terrain,"citadelle")
        val mots=Citadelle.mots()
        check(mots.size==128 && mots.toSet().size==128 && mots.none{it.isBlank() || '\n' in it})
        val contenu=mots.joinToString("\n",postfix="\n")
        val etapes=Histoire.etapes(j,"cit12")
        val modeles=etapes.map{it.cmd}
        check(modeles==listOf("wc -l mots.txt","shuf -n 4 mots.txt","citadelle force"))
        val marque="[force] exemples (ok)"
        val carnetInitial=Citadelle.carnet(j).lines().filter{it.isNotBlank()}
        val documentsInitiaux=CitadelleSimulee.documents(j).filterKeys{it!="citadelle/"+Citadelle.CARNET}
        var tirage=listOf<String>()
        fun bilan()=listOf(CitadelleSimulee.documents(j).toMap(),Citadelle.carnet(j),
            Histoire.leconId(j),Histoire.faits(j).toList(),Histoire.ailes(j).toList(),j.xp,j.total,j.etape,j.skills.toList())
        fun garde(fin:Boolean) {
            check(essais.get()==0 && Phare.actifs().isEmpty())
            check(!File(cit,"mots.txt").exists() && !File(cit,Citadelle.CARNET).exists())
            val docs=CitadelleSimulee.documents(j)
            check(docs["citadelle/mots.txt"]==contenu && contenu.count{it=='\n'}==128)
            val ajouts=if(fin) setOf("LISEZ_MOI.txt","salle_vide.txt",".cave_oubliee/note.txt",
                ".cave_oubliee/.plus_profond/plan_du_donjon.txt").map{"citadelle/boites/enumeration/"+it}.toSet()
                else emptySet()
            check(docs.keys-documentsInitiaux.keys==ajouts+("citadelle/"+Citadelle.CARNET))
            check(docs.filterKeys{it!="citadelle/"+Citadelle.CARNET && it !in ajouts}==documentsInitiaux)
            check(CitadelleSimulee.scellee(j) && Citadelle.dansCarnet(j,"facteur"))
            val lignes=Citadelle.carnet(j).lines().filter{it.isNotBlank()}
            check(lignes.filterNot{it.startsWith("[force]")}==carnetInitial)
            check(lignes.filter{it.startsWith("[force]")}==if(fin) listOf(marque) else emptyList<String>())
            check(!Histoire.fini(j,"citadelle") && "cit13" !in Histoire.faits(j))
            val q=Quetes.q(j)
            check("bouclier_miniature" !in Quetes.liste(q,"objets") && "gardien_de_la_citadelle" !in Quetes.liste(q,"titres"))
            if(tirage.isNotEmpty()) {
                val sauvegarde=Parties.fichierActif(app).readText()
                val module=j.extra.getJSONObject("citadelleSimulee")
                val etat=module.keys().asSequence().map{module.opt(it).toString()}.toList()
                check(tirage.none{it in etat})
                for(sep in listOf("-"," ","\\n","\",\"")) check(tirage.joinToString(sep) !in sauvegarde)
            }
        }
        fun pauseLexique(cmd:String,mauvaiseSalle:Boolean=false):String {
            val avant=bilan()
            val module=j.extra.getJSONObject("citadelleSimulee").toString()
            val fichier=Parties.fichierActif(app).readBytes()
            val terminal=if(mauvaiseSalle) Commandes(app,j,{j.terrain}) else commandes
            val r=terminal.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && r.aller==null) {"hors tour $cmd"}
            check(avant==bilan() && module==j.extra.getJSONObject("citadelleSimulee").toString())
            check(fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            return corps(r.texte)
        }
        var reprises=0
        var annulations=0
        var retablies=0
        check(Histoire.leconId(j)=="cit12" && j.etape==0 && Maison.rel(j,shell.dossier.path)=="citadelle")
        garde(false)
        val verrou=bilan()
        check(shell.executer("cat mots.txt")==contenu && shell.code==0)
        shell.executer("touch mots.txt")
        check(shell.code==126)
        for(cmd in listOf("wc -l ../mots.txt","wc -l /mots.txt","shuf -n 4 ../mots.txt","shuf -n 5 mots.txt",
            "shuf -n 4 mots.txt > autre.txt","shuf -n 4 mots.txt | sh","citadelle force exemple",
            "citadelle force ../mots.txt")) bloquer(cmd)
        check(verrou==bilan())
        for((k,e) in etapes.withIndex()) {
            val cle="cit12.$k"
            val cmd=e.cmd
            check(!Shell.exercice(cmd) && Commandes.modeleLexique(cmd))
            check(Histoire.leconId(j)=="cit12" && j.etape==k)
            val avant=bilan()
            for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
            annuler(cmd)
            annulations++
            check(avant==bilan()) {"annulation $cmd"}
            check("cd ~/terrain_terminagotchi/citadelle" in pauseLexique(cmd,true))
            if(k<2) pauseLexique(modeles[2])
            if(k>0) check(pauseLexique(modeles[0])=="128 mots.txt")
            if(k==2) repeat(2){check(pauseLexique(modeles[1])==tirage.joinToString("\n"))}
            val texte=corps(sim(cmd,e.cmd))
            when(k) {
                0 -> check(texte=="128 mots.txt")
                1 -> {
                    tirage=texte.split('\n')
                    check(tirage.size==4 && tirage.toSet().size==4 && tirage.all{it in mots})
                }
                2 -> {
                    check((if(langue=="fr") "Exemples du jeu" else "Game examples") in texte)
                    check(e.bravo==t("cit.force.jamais"))
                    val exemple=tirage.joinToString("-")
                    check(t("cit.force.mots4","exemple" to exemple) in texte)
                    check(listOf("mots6","des6","morale","jamais").all{t("cit.force.$it") in texte})
                }
            }
            val fait=bilan()
            verifierReprise()
            reprises++
            garde(k==2)
            check(fait==bilan()) {"reprise $cle"}
            retablies++
            println("OK P123 $langue $cle "+e.cmd)
        }
        acquis("cit12")
        check(retablies==3 && annulations==3 && reprises==3)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)=="cit13" && j.etape==0)
            pauseLexique(modeles[2])
            verifierReprise()
            garde(true)
            check(bilan()==fin && Histoire.faits(j).count{it=="cit12"}==1)
        }
        println("OK P1.23 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, 128 mots, tirage stable, arrêt avant cit13")
    }
    lexiqueCitadelle()
    fun boitesCitadelle() {
        val initial=controles
        val gr=Histoire.graine(j)
        val ids=listOf("enumeration","droits","secrets")
        val genres=if(langue=="fr") listOf("entree","donjon") else listOf("donjon","entree")
        val gains=mapOf("enumeration" to "citadelle.boite","droits" to "citadelle.boite.droits","secrets" to "citadelle.boite.secrets")
        val cave=".cave_oubliee"
        val historique=".historique_fictif"
        val archives=File(j.terrain,"citadelle/boites")
        val base="citadelle/boites/"
        val finies=mutableSetOf<String>()
        var annulations=0
        var reprises=0
        var retablies=0
        fun drapeau(id:String,genre:String)=Citadelle.drapeau(gr,id,genre)
        fun docs()=CitadelleSimulee.documents(j)
        fun lire(id:String,rel:String)=docs()[base+id+"/"+rel] ?: error("document $id/$rel")
        fun nb(note:String)=Citadelle.carnet(j).lines().count{it==note}
        fun faveurs(id:String):Int {
            val a=Recompenses.etat(j).getJSONArray("faveurs")
            return (0 until a.length()).count{a.getJSONObject(it).optString("exploit")==gains.getValue(id)}
        }
        fun bilan()=listOf(docs().toMap(),Citadelle.carnet(j),ids.map{Citadelle.modesBoite(j,it).toMap()},
            Histoire.leconId(j),Histoire.faits(j).toList(),Histoire.ailes(j).toList(),j.xp,j.total,j.etape,
            ids.map{ id -> val faits=Recompenses.etat(j).getJSONObject("exploits")
                val gain=gains.getValue(id)
                (if(faits.has(gain)) faits.getLong(gain) else null) to faveurs(id) })
        fun garde() {
            check(essais.get()==0 && Phare.actifs().isEmpty() && (!archives.exists() || archives.walkTopDown().none{it.isFile}))
            check(!Histoire.fini(j,"citadelle") && "cit16" !in Histoire.faits(j))
            check(nb("[force] exemples (ok)")==1 && CitadelleSimulee.scellee(j))
            val q=Quetes.q(j)
            check("bouclier_miniature" !in Quetes.liste(q,"objets") && "gardien_de_la_citadelle" !in Quetes.liste(q,"titres"))
            for(id in ids) {
                val fini=id in finies
                check(Recompenses.etat(j).getJSONObject("exploits").has(gains.getValue(id))==fini)
                check(faveurs(id)==if(fini) 1 else 0)
                check(nb("[inspecteur] $id (ok)")==if(fini) 1 else 0)
                if(fini) {
                    check(nb("[drapeaux] $id (ok)")==1 && genres.all{nb("[drapeau] $id $it (ok)")==1})
                    check(Citadelle.inspecter(checkNotNull(Citadelle.boite(id)),Citadelle.modesBoite(j,id),id=="secrets").all{it.second})
                }
            }
        }
        fun pauseBoite(cmd:String,ailleurs:Boolean=false):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val terminal=if(ailleurs) Commandes(app,j,{j.terrain}) else commandes
            val r=terminal.executer(cmd) ?: error("commande attendue dans le jeu")
            check(r.sansTour && r.texte.isNotBlank() && r.aller==null && !r.carte && !r.sonMenu)
            check(avant==bilan() && fichier.contentEquals(Parties.fichierActif(app).readBytes()))
            return corps(r.texte)
        }
        fun preparer(cmd:String) {
            val avant=bilan()
            for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
            annuler(cmd)
            annulations++
            check(avant==bilan()) {"annulation de la boîte"}
        }
        fun reprise(cle:String) {
            val avant=bilan()
            verifierReprise()
            reprises++
            garde()
            check(avant==bilan()) {"reprise $cle"}
        }
        fun mode(id:String,rel:String,octal:String) {
            check(Citadelle.modesBoite(j,id)[rel]==octal.toInt(8)) {"mode $id/$rel attendu $octal"}
        }
        fun verifierListe(id:String,texte:String) {
            val lignes=texte.lines().map{it.trim().replace(Regex("\\s+")," ")}
            val attendues=when(id) {
                "enumeration" -> {
                    mode(id,cave,"755")
                    listOf("drwxr-xr-x $cave","-rw-r--r-- LISEZ_MOI.txt","-rw-r--r-- salle_vide.txt")
                }
                "droits" -> {
                    mode(id,"journal_secret.txt","644")
                    mode(id,"ronde.sh","757")
                    listOf("-rw-r--r-- LISEZ_MOI.txt","-rw-r--r-- journal_secret.txt","-rwxr-xrwx ronde.sh")
                }
                else -> {
                    mode(id,historique,"644")
                    mode(id,"config.ini","644")
                    listOf("-rw-r--r-- $historique","-rw-r--r-- LISEZ_MOI.txt","-rw-r--r-- config.ini")
                }
            }
            check(lignes.sorted()==attendues.sorted()) {"liste $id : $lignes"}
        }
        fun verifierMarqueurs(id:String,texte:String) {
            val chemins=when(id) {
                "enumeration" -> mapOf("entree" to "$cave/note.txt","donjon" to "$cave/.plus_profond/plan_du_donjon.txt")
                "droits" -> mapOf("entree" to "journal_secret.txt","donjon" to "ronde.sh")
                else -> mapOf("entree" to historique,"donjon" to "config.ini")
            }
            for((genre,rel) in chemins) {
                val marque=drapeau(id,genre)
                check(marque in lire(id,rel))
                check(texte.lines().count{marque in it && rel in it}==1)
            }
        }
        fun validerDrapeaux(id:String,cle:String,modele:String,grep:String) {
            val premier=drapeau(id,genres.first())
            val second=drapeau(id,genres.last())
            val faux=premier.dropLast(2)+(if(premier[premier.length-2]=='0') "1" else "0")+"}"
            val autre=drapeau(ids.first{it!=id},genres.first())
            val debut=j.etape
            val prefixe="citadelle drapeau "
            pauseBoite(modele)
            pauseBoite(prefixe+faux)
            pauseBoite(prefixe+autre)
            verifierMarqueurs(id,pauseBoite(grep))
            preparer(prefixe+premier)
            sim(prefixe+premier,modele)
            check(j.etape==debut && nb("[drapeau] $id "+genres.first()+" (ok)")==1)
            check(nb("[drapeau] $id "+genres.last()+" (ok)")==0 && nb("[drapeaux] $id (ok)")==0)
            reprise("$cle premier")
            pauseBoite(prefixe+premier)
            pauseBoite(prefixe+autre)
            verifierMarqueurs(id,pauseBoite(grep))
            preparer(prefixe+second)
            sim(prefixe+second,modele)
            check(j.etape==debut+1 && genres.all{nb("[drapeau] $id $it (ok)")==1})
            check(nb("[drapeaux] $id (ok)")==1 && nb("[inspecteur] $id (ok)")==0)
        }
        check(Histoire.leconId(j)=="cit13" && j.etape==0 && Maison.rel(j,shell.dossier.path)=="citadelle")
        garde()
        val verrou=bilan()
        for(cmd in listOf("citadelle boites ../","citadelle inspecteur ../","citadelle drapeau TG{autre}",
            "citadelle rotation ../","rm boites/secrets/*","rm ../boites/secrets/.historique_fictif",
            "chmod o-rwx ../boites/droits/*","find ../boites/droits -perm -o+w","grep -r \"TG{\" ../boites/enumeration")) bloquer(cmd)
        check(verrou==bilan())
        for((i,id) in ids.withIndex()) {
            val lecon="cit"+(13+i)
            val etapes=Histoire.etapes(j,lecon)
            val grep=etapes.single{it.cmd.startsWith("grep ")}.cmd
            val inspecteur=etapes.last().cmd
            val position=etapes.indexOfFirst{it.cmd=="citadelle drapeau ?"}
            check(etapes.size==6 && position==if(id=="secrets") 2 else 3)
            for((k,e) in etapes.withIndex()) {
                val cle="$lecon.$k"
                val cmd=e.cmd
                check(Histoire.leconId(j)==lecon && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(k<5) pauseBoite(inspecteur)
                if(cle=="cit15.5") check(t("cit.drapeau.perime") in pauseBoite("citadelle drapeau "+drapeau(id,"donjon")))
                if(k==position+1) verifierMarqueurs(id,pauseBoite(grep))
                if(k==position) validerDrapeaux(id,cle,cmd,grep)
                else if(cmd.startsWith("ls ")) verifierListe(id,taper(cmd).trimEnd())
                else {
                    preparer(cmd)
                    pauseBoite(cmd,true)
                    val texte=corps(sim(cmd,e.cmd))
                    when(cle) {
                        "cit13.0" -> check(t("cit.boites.titre") in texte && ids.all{t("cit.boite.$it") in texte})
                        "cit13.2","cit14.2","cit15.1" -> verifierMarqueurs(id,texte)
                        "cit13.4" -> {
                            mode(id,cave,"750")
                            check(shell.executer("ls -la boites/enumeration").lines().any {
                                it.startsWith("drwxr-x---") && it.endsWith(cave)
                            })
                            for(x in listOf("touch boites/enumeration/note.txt","mkdir boites/enumeration/essai",
                                "cat boites/enumeration/absent.txt")) {
                                shell.executer(x)
                                check(shell.code==126 && !archives.exists())
                                controles++
                            }
                        }
                        "cit14.1" -> check(texte=="boites/droits/ronde.sh")
                        "cit14.4" -> {
                            mode(id,"journal_secret.txt","640")
                            mode(id,"ronde.sh","750")
                            check(pauseBoite(etapes[1].cmd)=="∅")
                        }
                        "cit15.3" -> {
                            check(docs()[base+id+"/"+historique]==null && Citadelle.modesBoite(j,id)[historique]==null)
                            check(drapeau(id,"donjon") in lire(id,"config.ini") && nb("[rotation] secrets (ok)")==0)
                        }
                        "cit15.4" -> {
                            mode(id,"config.ini","600")
                            val config=lire(id,"config.ini")
                            check("🔄" in config && "TG{" !in config && docs()[base+id+"/"+historique]==null)
                            check(nb("[rotation] secrets (ok)")==1)
                        }
                        "cit13.5","cit14.5","cit15.5" -> {
                            check(t("cit.inspecteur.maitrisee","boite" to t("cit.boite.$id")) in texte)
                            finies.add(id)
                        }
                        else -> error(cle)
                    }
                }
                reprise(cle)
                if(!cmd.startsWith("ls ")) {
                    retablies++
                    println("OK P124 $langue $cle "+e.cmd)
                }
            }
            acquis(lecon)
            check(Histoire.faits(j).count{it==lecon}==1)
            pauseBoite(inspecteur)
        }
        check(annulations==18 && reprises==21 && retablies==15)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)=="cit16" && j.etape==0)
            pauseBoite("citadelle rotation secrets")
            pauseBoite("citadelle drapeau "+drapeau("secrets","donjon"))
            verifierReprise()
            garde()
            check(bilan()==fin && nb("[rotation] secrets (ok)")==1 && "cit16" !in Histoire.faits(j))
        }
        println("OK P1.24 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, trois boîtes, arrêt avant cit16")
    }
    boitesCitadelle()
    fun vagueCitadelle() {
        val initial=controles
        val etapes=Histoire.etapes(j,"cit16")
        val ss="ss -tln"
        val vague="citadelle vague"
        val tableau="citadelle tableau"
        check(etapes.map{it.cmd}==listOf(ss,vague,tableau))
        val trouver="find . -name \"*.glitch\""
        val retirer="$trouver -delete"
        val regarder="citadelle ps"
        val arreter="kill 4256"
        val nom="secrets_du_pont_levis.txt"
        val fermer="chmod 600 $nom"
        val lieux=listOf("cour/vague_3.glitch","remparts/vague_1.glitch","tours/est/.vague_2.glitch")
        val exploit="citadelle.vague"
        val salle=File(j.terrain,"citadelle")
        val acquisBoites=CitadelleSimulee.documents(j).filterKeys{it.startsWith("citadelle/boites/")}
        var reprises=0
        var annulations=0
        var incidents=3
        var fantomes=1
        var ouverts=1
        fun mode()=CitadelleSimulee.mode(j,"citadelle/$nom")
        fun faveurs():List<Int> {
            val a=Recompenses.etat(j).getJSONArray("faveurs")
            return (0 until a.length()).map{a.getJSONObject(it)}.filter{it.optString("exploit")==exploit}.map{it.getInt("reste")}
        }
        fun progression()=listOf(j.xp,j.total,j.etape,j.skills.toList(),Histoire.faits(j).toList(),Histoire.ailes(j).toList(),
            Recompenses.etat(j).getJSONObject("exploits").optLong(exploit,-1L),faveurs())
        fun bilan()=listOf(progression(),CitadelleSimulee.documents(j).toMap(),Citadelle.carnet(j),Citadelle.glitchs(j).sorted(),mode(),j.extra.optJSONObject("vagueSimulee")?.toMap())
        fun gains(fin:Boolean) {
            val n=if(fin) 1 else 0
            check(Histoire.faits(j).count{it=="cit16"}==n && Histoire.ailes(j).count{it=="citadelle"}==n)
            check(Histoire.fini(j,"citadelle")==fin && Citadelle.dansCarnet(j,"vague","repoussee")==fin)
            check(Citadelle.carnet(j).lines().count{it.startsWith("[vague]") && it.endsWith("(repoussee)")}==n)
            val exploits=Recompenses.etat(j).getJSONObject("exploits")
            check(exploits.has(exploit)==fin && listOf("citadelle.boite","citadelle.boite.droits","citadelle.boite.secrets").all{exploits.has(it)})
            check(faveurs()==if(fin) listOf(Recompenses.conf().getInt("bonus_variante")) else emptyList<Int>())
            val q=Quetes.q(j)
            val a=q.getJSONArray("souvenirs")
            check(Quetes.liste(q,"objets").count{it=="bouclier_miniature"}==n)
            check(Quetes.liste(q,"titres").count{it=="gardien_de_la_citadelle"}==n)
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="citadelle" && a.optJSONArray(it)?.optString(0)=="chap"}==n)
        }
        fun garde() {
            check(essais.get()==0 && Phare.actifs().isEmpty())
            check(glitchTemoin.readText()=="ancien" && (lieux+nom).none{File(salle,it).exists()})
            val docs=CitadelleSimulee.documents(j)
            check(acquisBoites==docs.filterKeys{it.startsWith("citadelle/boites/")})
            check(Citadelle.glitchs(j).sorted()==if(incidents==0) emptyList<String>() else lieux)
            for(rel in lieux) check((docs["citadelle/$rel"]!=null)==(incidents!=0))
            check(mode()==if(ouverts==0) "-rw-------" else "-rw-r--r--")
        }
        fun reprise(fin:Boolean=false) {
            val fait=bilan()
            verifierReprise()
            reprises++
            check(fait==bilan())
            garde()
            gains(fin)
        }
        fun preparer(cmd:String) {
            val avant=bilan()
            for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
            annuler(cmd)
            annulations++
            check(avant==bilan()) {"annulation $cmd"}
        }
        fun auxiliaire(cmd:String,change:Boolean=false,ailleurs:Boolean=false):String {
            val avant=bilan()
            val debut=progression()
            val fichier=Parties.fichierActif(app).readBytes()
            val terminal=if(ailleurs) Commandes(app,j,{j.terrain}) else commandes
            val r=terminal.executer(cmd) ?: error(cmd)
            check(r.sansTour && r.texte.isNotBlank() && !r.carte && r.aller==null && !r.sonMenu) {"hors tour $cmd"}
            check(debut==progression() && essais.get()==0 && Phare.actifs().isEmpty())
            check(r.sauverSansTour==change) {"sauvegarde auxiliaire $cmd"}
            if(r.sauverSansTour) j.sauver() else check(avant==bilan() && fichier.contentEquals(Parties.fichierActif(app).readBytes())) {"mutation $cmd"}
            return corps(r.texte)
        }
        fun tableauDeGarde(texte:String,fin:Boolean=false) {
            for((cle,n,vert) in Citadelle.tableau(incidents,fantomes,ouverts)) {
                val ligne=texte.lines().single{t("cit.tableau.$cle") in it}.trim()
                check(ligne.startsWith(if(vert) "✔" else "✖") && ligne.substringBefore(" → ").endsWith(" $n")) {"ligne $cle : $ligne"}
            }
            check(t(if(fin) "cit.vague.gagne" else "cit.vague.encore") in texte)
        }
        check(Histoire.leconId(j)=="cit16" && j.etape==0 && Maison.rel(j,shell.dossier.path)=="citadelle")
        gains(false)
        val verrou=bilan()
        for(cmd in listOf("ss -tln | sh","ss -tln /proc","citadelle vague ../","citadelle ps -A",
            "find .. -name \"*.glitch\" -delete","find . -name \"*\" -delete","kill -9 4256","kill 1",
            "chmod 600 ../$nom","chmod 777 $nom","citadelle tableau /sys")) bloquer(cmd)
        check(verrou==bilan())
        auxiliaire(vague)
        auxiliaire(tableau)
        preparer(ss)
        val ports=corps(sim(ss,etapes[0].cmd))
        check("LISTEN" in ports && "127.0.0.1:8042" in ports)
        check(j.etape==1 && Citadelle.glitchs(j).isEmpty())
        verifierReprise()
        reprises++
        gains(false)
        check(auxiliaire(ss)==ports)
        auxiliaire(vague,ailleurs=true)
        preparer(vague)
        val debut=corps(sim(vague,etapes[1].cmd))
        check(t("cit.vague.titre") in debut && t("cit.vague.texte") in debut && j.etape==2)
        tableauDeGarde(debut)
        reprise()
        println("OK P125 $langue cit16.1 "+etapes[1].cmd)
        tableauDeGarde(auxiliaire(tableau))
        tableauDeGarde(auxiliaire(vague))
        check(auxiliaire(retirer)==trouver)
        check(auxiliaire(arreter)==regarder)
        auxiliaire("kill 4242 4249")
        auxiliaire(fermer,ailleurs=true)
        garde()
        gains(false)
        fun entretien() {
            preparer(trouver)
            val fichiers=auxiliaire(trouver,true)
            check(fichiers.lines().map{it.removePrefix("./")}.sorted()==lieux)
            reprise()
            check(auxiliaire(trouver)==fichiers && retirer in auxiliaire(tableau))
            preparer(retirer)
            auxiliaire(retirer,true)
            incidents=0
            reprise()
            auxiliaire(retirer)
        }
        fun fantome() {
            preparer(regarder)
            val liste=auxiliaire(regarder,true)
            check(liste.lines().single{"4256" in it}.contains("vague_fictif"))
            check("4242" !in liste && "4249" !in liste)
            reprise()
            check(auxiliaire(regarder)==liste && arreter in auxiliaire(tableau))
            preparer(arreter)
            auxiliaire(arreter,true)
            fantomes=0
            reprise()
            auxiliaire(arreter)
            check(auxiliaire(regarder)==t("cit.ps.aucun"))
        }
        fun pont() {
            preparer(fermer)
            auxiliaire(fermer,true)
            ouverts=0
            reprise()
            auxiliaire(fermer)
        }
        if(langue=="fr") {
            entretien()
            tableauDeGarde(auxiliaire(tableau))
            fantome()
            tableauDeGarde(auxiliaire(tableau))
            pont()
        } else {
            pont()
            tableauDeGarde(auxiliaire(tableau))
            fantome()
            tableauDeGarde(auxiliaire(tableau))
            entretien()
        }
        check(j.etape==2 && Histoire.leconId(j)=="cit16")
        garde()
        gains(false)
        preparer(tableau)
        tableauDeGarde(corps(sim(tableau,etapes[2].cmd)),true)
        acquis("cit16")
        reprise(true)
        check(annulations==8 && reprises==8)
        val fin=bilan()
        repeat(2) {
            commandes.executer("aile citadelle")
            auxiliaire(vague)
            auxiliaire(tableau)
            auxiliaire(retirer)
            auxiliaire(arreter)
            auxiliaire(fermer)
            verifierReprise()
            gains(true)
            garde()
            check(fin==bilan())
        }
        println("OK P1.25 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, tableau vert et récompense unique")
    }
    vagueCitadelle()
    fun enigmesSphinx() {
        val initial=controles
        val salle=File(j.terrain,"crypte")
        val modeles=linkedMapOf(
            "cr2" to listOf("crypte avance","crypte recule","crypte demi","crypte fresque","crypte etoiles ?"),
            "cr3" to listOf("crypte empreinte 1","crypte empreinte 2","crypte compare","crypte sceau ?"))
        val motifs=mapOf("cr2.0" to "▲ → ●","cr2.1" to "● → ▲","cr2.2" to "▲ → ★",
            "cr2.3" to "★ ◆ ★ ● ★","cr3.0" to "▲ ● ★","cr3.1" to "▲ ◆ ★")
        val defi=mapOf("cr2" to "etoiles","cr3" to "sceau")
        val reponses=mapOf("cr2" to 3,"cr3" to 2)
        val faits=mutableSetOf<String>()
        fun cartes()=DocumentsJeu.documents(j).filterKeys{it.startsWith("crypte/messages/")}
        val originales=cartes()
        check(originales.keys==(1..5).map{"crypte/messages/message_$it.txt"}.toSet() && originales.values.all{!it.isNullOrBlank()})
        fun bilan()=listOf(j.module("crypte").toMap(),Crypte.carnet(j),cartes(),Histoire.faits(j).toList(),
            Histoire.ailes(j).toList(),Histoire.leconId(j),j.xp,j.total,j.etape,j.skills.toList())
        fun garde() {
            check(essais.get()==0 && Phare.actifs().isEmpty() && (!salle.exists() || salle.walkTopDown().none{it.isFile}))
            check(Histoire.fini(j,"citadelle") && Citadelle.dansCarnet(j,"vague","repoussee"))
            check(cartes()==originales)
            val carnet=Crypte.carnet(j)
            check(carnet.lines().count{it=="[demasque] 5 (ok)"}==1)
            check(DocumentsJeu.documents(j)["crypte/"+Crypte.CARNET]?.trimEnd()==carnet.trimEnd())
            for((id,nom) in defi) {
                val ok=id in faits
                check(j.module("crypte").optBoolean(nom)==ok)
                val attendues=if(ok) listOf("[$nom] "+reponses.getValue(id)+" (ok)") else emptyList()
                check(carnet.lines().filter{it.startsWith("[$nom]")}==attendues)
                check(Histoire.faits(j).count{it==id}==attendues.size)
            }
            check(!Histoire.fini(j,"crypte") && "cr4" !in Histoire.faits(j))
            val q=Quetes.q(j)
            check("sceau_miniature" !in Quetes.liste(q,"objets") && "sphinx_de_la_crypte" !in Quetes.liste(q,"titres"))
            val a=q.getJSONArray("souvenirs")
            check((0 until a.length()).none{a.optJSONArray(it)?.optString(1)=="crypte" && a.optJSONArray(it)?.optString(0)=="chap"})
        }
        fun pauseSphinx(cmd:String,ailleurs:Boolean=false):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val terminal=if(ailleurs) Commandes(app,j,{j.terrain}) else commandes
            val r=terminal.executer(cmd) ?: error(cmd)
            check(r.sansTour && !r.sauverSansTour && r.texte.isNotBlank() && r.aller==null && !r.carte && !r.sonMenu)
            check(avant==bilan() && fichier.contentEquals(Parties.fichierActif(app).readBytes())) {"mutation $cmd"}
            return corps(r.texte)
        }
        fun verifierMotif(cle:String,texte:String) {
            if(cle=="cr3.2") check(motifs.getValue("cr3.0") in texte && motifs.getValue("cr3.1") in texte)
            else check(motifs.getValue(cle) in texte) {"motif $cle"}
        }
        var reprises=0
        var annulations=0
        var retablies=0
        aile("crypte")
        check(Histoire.leconId(j)=="cr2" && j.etape==0)
        pauseSphinx("crypte avance")
        taper("cd ~/terrain_terminagotchi/crypte")
        check(Maison.rel(j,shell.dossier.path)=="crypte")
        garde()
        val verrou=bilan()
        for(cmd in listOf("crypte avance ../","crypte fresque 1","crypte empreinte 3","crypte compare ../",
            "crypte etoiles 6","crypte etoiles 1 2","crypte sceau 4","crypte sceau ../")) bloquer(cmd)
        check(verrou==bilan())
        for((id,attendues) in modeles) {
            val etapes=Histoire.etapes(j,id)
            check(etapes.map{it.cmd}==attendues)
            val bonne=reponses.getValue(id)
            val nom=defi.getValue(id)
            val resultat="crypte $nom $bonne"
            for((k,e) in etapes.withIndex()) {
                val cle="$id.$k"
                val choix=k==etapes.lastIndex
                val cmd=if(choix) resultat else e.cmd
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                if(k==0) {
                    val sujet=if(id=="cr2") (if(langue=="fr") "roue" else "wheel") else (if(langue=="fr") "empreinte" else "print")
                    check(sujet in Mission.detail(j).lowercase())
                    pauseSphinx(if(id=="cr2") "crypte compare" else "crypte avance")
                }
                val avant=bilan()
                for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                annuler(cmd)
                annulations++
                check(avant==bilan()) {"annulation $cmd"}
                pauseSphinx(cmd,true)
                if(choix) {
                    val aide=if(langue=="fr") "Réessaie" else "Try again"
                    check(aide in pauseSphinx(e.cmd))
                    for(n in 1..(if(id=="cr2") 5 else 3)) if(n!=bonne) check(aide in pauseSphinx("crypte $nom $n"))
                    for(i in 0 until k) verifierMotif("$id.$i",pauseSphinx(etapes[i].cmd))
                    garde()
                } else pauseSphinx(resultat)
                val texte=corps(sim(cmd,e.cmd))
                if(choix) {
                    check("[$nom] $bonne (ok)" in texte)
                    faits.add(id)
                } else verifierMotif(cle,texte)
                val fait=bilan()
                verifierReprise()
                reprises++
                garde()
                check(fait==bilan()) {"reprise $cle"}
                retablies++
                println("OK P126 $langue $cle "+e.cmd)
            }
            acquis(id)
        }
        check(annulations==9 && reprises==9 && retablies==9)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)=="cr4" && j.etape==0)
            pauseSphinx("crypte etoiles 3")
            pauseSphinx("crypte sceau 2")
            verifierReprise()
            garde()
            check(fin==bilan())
        }
        println("OK P1.26 $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, cinq cartes intactes, arrêt avant cr4")
    }
    enigmesSphinx()
    fun choixAccord(lot:Int, debut:String, finLot:String?, series:Map<String,List<Pair<String,Int>>>) {
        val initial=controles
        val salle=File(j.terrain,"crypte")
        val mots=series.values.flatten().map{it.first}
        val valides=mutableSetOf<String>()
        val terminees=mutableSetOf<String>()
        val reessai=if(langue=="fr") "Réessaie" else "Try again"
        fun cartes()=DocumentsJeu.documents(j).filterKeys{it.startsWith("crypte/messages/")}
        val originales=cartes()
        check(originales.size==5 && originales.values.all{!it.isNullOrBlank()})
        val acquisAvant=Crypte.carnet(j).lines().filter{it.isNotBlank()}
        val exploit="crypte.b6"
        fun faveurs():List<Int> {
            val a=Recompenses.etat(j).getJSONArray("faveurs")
            return (0 until a.length()).map{a.getJSONObject(it)}.filter{it.optString("exploit")==exploit}.map{it.getInt("reste")}
        }
        fun bilan()=listOf(Recompenses.etat(j).getJSONObject("exploits").optLong(exploit,-1L),faveurs(),j.module("crypte").toMap(),Crypte.carnet(j),Histoire.faits(j).toList(),Histoire.ailes(j).toList(),
            Histoire.leconId(j),j.xp,j.total,j.etape,j.skills.toList())
        fun garde() {
            check(essais.get()==0 && Phare.actifs().isEmpty() && (!salle.exists() || salle.walkTopDown().none{it.isFile}))
            check(cartes()==originales)
            val carnet=Crypte.carnet(j)
            val lignes=carnet.lines().filter{it.isNotBlank()}
            check(DocumentsJeu.documents(j)["crypte/"+Crypte.CARNET]?.trimEnd()==carnet.trimEnd())
            check(lignes.size==acquisAvant.size+valides.size && lignes.containsAll(acquisAvant))
            for(mot in mots) {
                val notes=lignes.filter{it.startsWith("[$mot]")}
                check(notes==if(mot in valides) listOf("[$mot] (ok)") else emptyList<String>()) {"marque $mot"}
            }
            for(id in series.keys) check(Histoire.faits(j).count{it==id}==if(id in terminees) 1 else 0)
            val fin="cr14" in terminees
            val n=if(fin) 1 else 0
            check(Histoire.fini(j,"crypte")==fin && Histoire.ailes(j).count{it=="crypte"}==n)
            if (finLot!=null) check(finLot !in Histoire.faits(j))
            check(Recompenses.etat(j).getJSONObject("exploits").has(exploit)==fin)
            check(faveurs()==if(fin) listOf(Recompenses.conf().getInt("bonus_legendaire")) else emptyList<Int>())
            val q=Quetes.q(j)
            check(Quetes.liste(q,"objets").count{it=="sceau_miniature"}==n)
            check(Quetes.liste(q,"titres").count{it=="sphinx_de_la_crypte"}==n)
            val a=q.getJSONArray("souvenirs")
            check((0 until a.length()).count{a.optJSONArray(it)?.optString(1)=="crypte" && a.optJSONArray(it)?.optString(0)=="chap"}==n)
        }
        fun sansEffet(cmd:String,ailleurs:Boolean=false):String {
            val avant=bilan()
            val fichier=Parties.fichierActif(app).readBytes()
            val terminal=if(ailleurs) Commandes(app,j,{j.terrain}) else commandes
            val r=terminal.executer(cmd) ?: error(cmd)
            check(r.sansTour && !r.sauverSansTour && r.texte.isNotBlank() && r.aller==null && !r.carte && !r.sonMenu)
            check(avant==bilan() && fichier.contentEquals(Parties.fichierActif(app).readBytes())) {"mutation $cmd"}
            return corps(r.texte)
        }
        var reprises=0
        var annulations=0
        var retablies=0
        var relectures=0
        check(Histoire.leconId(j)==debut && j.etape==0 && Maison.rel(j,shell.dossier.path)=="crypte")
        garde()
        for((id,serie) in series) {
            val etapes=Histoire.etapes(j,id)
            check(etapes.map{it.cmd}==serie.map{"crypte "+it.first+" ?"})
            for((k,e) in etapes.withIndex()) {
                val cle="$id.$k"
                val (mot,choix)=serie[k]
                val cmd="crypte $mot $choix"
                check(Histoire.leconId(j)==id && j.etape==k) {"$cle obtenu "+Histoire.leconId(j)+"."+j.etape}
                val detail=Mission.detail(j)
                // Le compteur (1/2) contient lui aussi « 2) ». Comparer les options de la consigne affichée.
                check(e.dit in detail && e.dit.indexOf("1)") >= 0 && e.dit.indexOf("1)") < e.dit.indexOf("2)")) {"options $cle"}
                if(lot==29) {
                    check((if(langue=="fr") "Remplace ?" else "Replace ?") in detail)
                    check(e.exploit==if(mot=="hommage") exploit else null)
                    val repere=when(mot) {
                        "croquis" -> "croquis datés" to "dated sketches"
                        "limite" -> "Crypte aujourd’hui" to "Crypt today"
                        "marque" -> "Plume et étoile" to "Feather and star"
                        "etiquette" -> "Ailes de Lune" to "Blades by Lune"
                        "pause" -> "Fermer le rideau" to "Close the curtain"
                        "hommage" -> "Rendre le moulin" to "Return the windmill"
                        else -> null
                    }
                    if(repere!=null) check((if(langue=="fr") repere.first else repere.second) in detail) { cle }
                }
                if(lot==28) {
                    val indice=when (mot) {
                        "sac" -> if(langue=="fr") "deux lunes et un soleil" else "two moons and one sun"
                        "preuve" -> if(langue=="fr") "Toutes les prédictions" else "All predictions"
                        "compte" -> if(langue=="fr") "lune, soleil, lune" else "moon, sun, moon"
                        "citation" -> if(langue=="fr") "deux fois sur trois" else "twice out of three"
                        "doublon" -> if(langue=="fr") "neuf copies" else "nine copies"
                        else -> if(langue=="fr") "Remplace ?" else "Replace ?"
                    }
                    check(indice in detail) { "texte $langue $cle" }
                }
                check(e.bravo.isNotBlank() && e.bravo!=e.bravoCle)
                val avant=bilan()
                for(saisie in listOf("0","3","1 2","Pixou","exemple.invalid","../exemple","000")) bloquer("crypte $mot $saisie")
                for(fin in listOf("; id"," | sh"," && pwd","\nls"," > ../x"," /proc/version")) bloquer(cmd+fin)
                annuler(cmd)
                annulations++
                check(avant==bilan()) {"annulation $cmd"}
                sansEffet(cmd,true)
                if(k<serie.lastIndex) {
                    val (suivant,rep)=serie[k+1]
                    sansEffet("crypte $suivant $rep")
                }
                sansEffet(if(id=="cr4") "crypte coffre 1" else "crypte secret 2")
                check(reessai in sansEffet(e.cmd))
                val erreur=sansEffet("crypte $mot "+(3-choix))
                check(reessai in erreur && e.bravo in erreur)
                if(k==serie.lastIndex) for(i in 0 until k) {
                    val (ancien,rep)=serie[i]
                    check(etapes[i].bravo in sansEffet("crypte $ancien $rep")) {"relecture $id.$i"}
                    relectures++
                }
                garde()
                val texte=corps(sim(cmd,e.cmd))
                check(e.bravo in texte) {"retour $cle"}
                check(valides.add(mot))
                if(k==serie.lastIndex) terminees.add(id)
                val fait=bilan()
                verifierReprise()
                reprises++
                garde()
                check(fait==bilan()) {"reprise $cle"}
                retablies++
                println("OK P1$lot $langue $cle "+e.cmd)
            }
            acquis(id)
        }
        val total=when(lot){27 -> 15; 28 -> 20; else -> 12}
        check(annulations==total && reprises==total && retablies==total && relectures==total-series.size)
        val fin=bilan()
        repeat(2) {
            check(Histoire.leconId(j)==finLot && j.etape==0)
            if(finLot==null) {
                commandes.executer("aile crypte")
                check(fin==bilan())
                garde()
            }
            for(serie in series.values) {
                val (nom,rep)=serie.last()
                sansEffet("crypte $nom $rep")
            }
            verifierReprise()
            garde()
            check(fin==bilan())
        }
        val etat=if(finLot==null) "fin de la Crypte" else "arrêt avant $finLot"
        println("OK P1.$lot $langue : "+(controles-initial)+" refus, $annulations annulations, $reprises reprises, $relectures relectures, $etat")
    }
    choixAccord(27,"cr4","cr7",linkedMapOf(
            "cr4" to listOf("secret" to 2,"pression" to 1,"aide" to 2,"alerte" to 1),
            "cr5" to listOf("coffre" to 1,"partage" to 2,"attente" to 2,"refus" to 1),
            "cr6" to listOf("dessin" to 2,"accord" to 1,"public" to 2,"retrait" to 2,
                "copie" to 1,"erreur" to 1,"soutien" to 2)))
    choixAccord(28,"cr7","cr12",linkedMapOf(
        "cr7" to listOf("sac" to 1,"possible" to 2,"suite" to 2,"certain" to 1),
        "cr8" to listOf("promesse" to 2,"preuve" to 1),
        "cr9" to listOf("date" to 1,"source" to 2,"compte" to 2),
        "cr10" to listOf("origine" to 2,"citation" to 1,"contexte" to 1,"omission" to 2,
            "rumeur" to 1,"correction" to 2,"nuance" to 2),
        "cr11" to listOf("temoins" to 1,"doublon" to 2,"ecart" to 1,"bilan" to 2)))
    choixAccord(29,"cr12",null,linkedMapOf(
        "cr12" to listOf("croquis" to 1,"essai" to 2,"auteur" to 1,"merite" to 2),
        "cr13" to listOf("invitation" to 2,"limite" to 1,"marque" to 1,"doute" to 2),
        "cr14" to listOf("vitrine" to 2,"etiquette" to 1,"pause" to 2,"hommage" to 1)))
    verifierReprise()
    val attenduesFin=Histoire.CHAPITRES.flatMap{it.lecons}
    val termineesFin=Histoire.faits(j)
    check(attenduesFin.size==165 && termineesFin.size==165 && attenduesFin.toSet()==termineesFin.toSet())
    check(Histoire.CHAPITRES.all{c->Histoire.ailes(j).count{it==c.id}==1})
    check(Histoire.chapitreCourant(j)==null && Histoire.leconId(j)==null && j.etape==0)
    check((if(langue=="fr") "sceau miniature" else "miniature seal") in Histoire.dire(j,"hist.crypte.fin"))
    check((if(langue=="fr") "créateurs du moulin" else "windmill’s creators") in t("recomp.crypte.b6"))
    println("OK fin $langue 165/165")
    println("OK parcours : " + Histoire.faits(j).joinToString())
    // Partie synthétique v1. La migration du scénario doit être idempotente.
    val ancien = AppareilSS(File(args[1],"ancien-$langue").apply {check(mkdir())},File(args[0]))
    Parties.nouvelle(ancien)
    val source = Jeu(ancien)
    source.nom="Temoin"
    source.xp=1234
    source.historique.add("web exemple.invalid")
    source.extra.put("histoire",org.json.JSONObject().put("v",1).put("chap","grenier")
        .put("faits",org.json.JSONArray(listOf("t0","reveil1","nid0","nid1")))
        .put("ailes",org.json.JSONArray(listOf("reveil","nid"))))
    source.terrain.mkdirs()
    val lettre=File(source.terrain,"message.txt").apply {writeText("fictif")}
    source.sauver()
    check(org.json.JSONObject(Parties.fichierActif(ancien).readText()).getJSONObject("extra")
        .getJSONObject("histoire").getInt("v")==1)
    repeat(2) {
        val migre = Jeu(ancien)
        check(Histoire.h(migre).getInt("v")==4)
        val faits = Histoire.faits(migre)
        check(faits.size==7 && faits.containsAll(listOf("t0","reveil1","nid0","nid1","debarras","secrets","racine")))
        check(migre.nom=="Temoin" && migre.xp==1234 && lettre.readText()=="fictif")
        val rappel=migre.historique.last()
        check(!Shell.exercice(rappel) && !Commandes.locale(rappel))
        migre.sauver()
    }
    println("OK migration histoire v1 vers v4, deux reprises, ancien rappel refusé")
    check(essais.get()==0)
    println("OK réseau : six refus, zéro tentative réseau ou processus")
    println("OK classes release : 14 refus, partie inchangée, éclosion, trois leçons du Réveil, Boussole, dossier et lit, sauvegarde, reprise")
}
""")
    subprocess.run(["kotlinc","-Xskip-metadata-version-check","-jvm-target","17","-cp",cp,
                    *tmp.glob("*.kt"),"-nowarn","-d",tmp/"tests.jar"],check=True)
    for nom,lang in (("SanteSauvegardeKt","fr"),("ParcoursKt","fr"),("ParcoursKt","en")):
        subprocess.run(["java","-Djava.io.tmpdir="+str(tmp),"-cp",str(tmp/"tests.jar")+os.pathsep+cp,
                        nom,args.assets.resolve(),tmp,lang],check=True)
    for lang in ("fr","en"):
        with tempfile.TemporaryDirectory(dir=tmp) as autre:
            subprocess.run(["java","-Djava.io.tmpdir="+autre,"-cp",str(tmp/"tests.jar")+os.pathsep+cp,
                            "ParcoursKt",args.assets.resolve(),autre,lang,"direct"],check=True)

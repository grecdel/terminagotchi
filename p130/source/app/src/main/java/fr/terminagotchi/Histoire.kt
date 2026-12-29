package fr.terminagotchi

import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * « L'éveil du Terminaworld » (titre provisoire, une seule clé : lex.ch.maison) : le fil conducteur du
 * Terminagotchi, en 10 chapitres (portage de pc/tg/histoire.py). Ancien nom : « La Maison endormie ».
 *
 * Le monde à explorer : terrain_terminagotchi = le Terminaworld (sa racine = le carrefour), ~ = le camp de base,
 * dossier = un lieu, fichier = un objet, texte = un parchemin, dossier caché = un passage secret, tree = la carte
 * du monde. Les lieux gardent les vieux noms écrits sur leurs panneaux (les vrais dossiers ne changent pas) :
 * vestibule (l'entrée du monde), grenier (une forêt), cave (une caverne), bibliotheque (engloutie), etc.
 * L'enfant trouve un œuf à l'entrée du monde endormi : le téléphone. Les monstres de 10 familles se sont installés
 * chacun dans un lieu. Avec sa créature, il réveille le monde lieu par lieu. Chaque chapitre a un vrai problème à
 * résoudre ; les commandes sont les outils pour le résoudre.
 *
 *    1 reveil        Le réveil                 pwd, ls, cd, puis cd / (l'œuf, puis le voyage jusqu'à la Racine)
 *    2 nid           Le nid                    mkdir, touch, rmdir, rm -r, >, cat   (un nid, un lieu en trop, un repas)
 *    3 grenier       La forêt du Grenier       ls -R, mv, cp, rm        (des lianes ont tout mélangé)
 *    4 cave          La caverne des Démons     whoami, id, chmod, puis les lieux du gardien (/etc, /bin, /var/log)
 *    5 bibliotheque  La bibliothèque engloutie find, cat, grep, head, wc, et les tuyaux | sort
 *    6 machines      La salle des machines du volcan  free, du, rm, df, uptime, uname, getprop
 *    7 dortoir       Le dortoir des brumes     ps, ps | wc, date        (des fantômes refusent de dormir)
 *    8 atelier       La petite forge des Constructs (§ 2.19) : scripts (sh, ~/.tgrc, for, if), puis le Doom à construire
 *    9 tour          La tour des nuages        ping, ifconfig, hostname, web
 *   10 coeur         Le cœur du monde          rev, ls -a, find, cat >, grep | wc, puis Abyssor
 *   (+ telephone : le jardin du téléphone, ouvre, lampe, sms… hors compte des ailes)
 *
 * Le Terminaworld, c'est TOUT le système de fichiers, simulé par Racine.kt (/, /home, ~ = /home/explorateur, /etc, /bin,
 * /tmp, /var/log, /dev, /proc) : « Voyage jusqu'à la Racine » (fin du chapitre 1) et « Les lieux du gardien » (fin du
 * chapitre 4) y emmènent, en lecture seule. Une étape dont « ou » ou « ici » commence par / attend un lieu du
 * Terminaworld hors de la zone d'aventure (« / », « /home/explorateur »). Chaque étape a sa version « pour les grands »
 * (clé <étape>.adulte, Etape.adulte, G-32).
 *
 * Mêmes règles que sur PC : après le chapitre 2, les ailes 3 à 9 se réveillent dans l'ordre qu'on veut. On choisit
 * une aile en y entrant (cd grenier) ou avec « aile <nom> ». On peut changer d'aile en cours de route : l'étape
 * atteinte est gardée (« pas »). Le chapitre 10 s'ouvre quand au moins 5 ailes sont réveillées. Le niveau demandé
 * suit le nombre d'ailes déjà réveillées, et les étapes « expert » n'apparaissent qu'à partir du niveau 10.
 * Pendant un chapitre, sa famille de monstres est attirée (même champ « attire » que l'attirance par commande,
 * vérifiable par le serveur : la commande de la famille doit avoir été goûtée ; git pour les Constructs n'existe
 * pas sur le téléphone, ils ne sont donc attirés que si git a été goûtée ailleurs… ou tapée pour rien).
 *
 * Différences avec le PC (les commandes qui n'existent pas sur le téléphone) : pas de tree (ls -R), pas de sudo
 * (id), pas de less (cat), pas de sleep &, jobs ni kill (le dortoir compte et fait dormir les fantômes avec ps | wc
 * et date, la même limite que la famille Processus), pas de git (l'atelier fabrique le Doom), pas de curl, nslookup
 * ni ssh (la tour : hostname et web). Les leçons des branches d'avant (téléphone, système, tuyaux, scripts, créateur)
 * sont rangées dans les chapitres. Les textes propres au téléphone sont les clés « hista.* » (elles remplacent les
 * clés « hist.* » du même nom, voir cle()).
 *
 * Sauvegarde : module « histoire » = {chap, faits (leçons finies), ailes (chapitres finis), pas (étape gardée par
 * leçon), ouverts (chapitres annoncés), carnet ({commande: chapitre}), meubles, suggere, annonce, born, v}.
 * Les anciennes sauvegardes (lecon / etape / arbre) sont rangées dans les bons chapitres (migrer) ; v 1 → 2 : la
 * leçon « Une pièce en trop » (debarras) est insérée dans le chapitre 2 sans casser les parties en cours (versionV2).
 */
object Histoire {
    const val NIVEAU_EXPERT = 10
    const val AILES_POUR_LE_COEUR = 5

    class Chapitre(
        val id: String, val n: Int, val piece: String, val famille: String?, val lecons: List<String>,
        val niveaux: List<Int>? = null, val objet: String? = null, val titre: String? = null,
        /** un monde du Carrefour (phase 5) : il s'ouvre selon ses prérequis du tronc commun (Port.ouvert) */
        val monde: Boolean = false,
    )

    val CHAPITRES = listOf(
        Chapitre("reveil", 1, "vestibule", null, listOf("t0", "reveil1", "racine"), listOf(2, 2, 2), "veilleuse"),
        Chapitre("nid", 2, "nid", null, listOf("nid0", "debarras", "nid1", "secrets"), listOf(3, 3, 4, 4), "coussin"),
        Chapitre("grenier", 3, "grenier", "Sylvestres", listOf("grenier0", "t4"), null, "plante", "jardinier"),
        Chapitre("cave", 4, "cave", "Démons", listOf("cave0", "t3", "gardien"), null, "cadenas_dore", "gardien_des_cles"),
        Chapitre("bibliotheque", 5, "bibliotheque", "Abyssaux", listOf("biblio0", "biblio1", "tuyaux0", "tuyaux1"), null,
            "marque_page", "bibliothecaire"),
        Chapitre("machines", 6, "salle_des_machines", "Élémentaires", listOf("machines0", "systeme1", "systeme2"), null,
            "ventilateur", "mecanicien"),
        Chapitre("dortoir", 7, "dortoir", "Morts-vivants", listOf("dortoir0", "dortoir1"), null, "boite_a_musique", "veilleur"),
        Chapitre("atelier", 8, "atelier", "Constructs",
            listOf("atelier0", "scripts0", "scripts1", "scripts2", "createur0", "createur1", "createur2"), null, "robot_jouet", "inventeur"),   // « la petite forge des Constructs » (§ 2.19)
        Chapitre("tour", 9, "tour", "Célestes", listOf("tour0", "tour1"), null, "telescope", "astronome"),
        Chapitre("coeur", 10, "coeur", "Aberrations", listOf("coeur0", "coeur1", "coeur2"), listOf(10, 11, 12), "couronne", "heros"),
        // le jardin du téléphone (les leçons propres à Android), hors compte des ailes
        Chapitre("telephone", 0, "jardin", null, listOf("telephone0", "telephone1", "telephone2"), null, "antenne"),
        // phase 5 : les mondes du Carrefour, un par un (docs/programme.md § 7.14). Le premier : le Port (Port.kt).
        Chapitre("port", 11, "port", "Célestes", Port.IDS, null, "phare_miniature", "capitaine_du_port", monde = true),
        // le deuxième : la Citadelle (Citadelle.kt), la cybersécurité défensive
        Chapitre("citadelle", 12, "citadelle", "Démons", Citadelle.IDS, null, "bouclier_miniature", "gardien_de_la_citadelle", monde = true),
        // le troisième : la Crypte des Codes (Crypte.kt), la cryptographie et la blockchain (explication technique)
        Chapitre("crypte", 13, "crypte", "Morts-vivants", Crypte.IDS, null, "sceau_miniature", "sphinx_de_la_crypte", monde = true),
        // le quatrième : la Salle des Rouages (Machines.kt), le matériel ; chapitre « machinerie » (« machines » est l'aile
        // du volcan), lieu machines/
        Chapitre("machinerie", 14, "machines", "Constructs", Machines.IDS, null, "carte_mere_miniature", "architecte_des_machines", monde = true),
        // le cinquième : la Tour des Ondes (Ondes.kt), la radio, LoRa et les réseaux maillés ; lieu ondes/ (« tour » est l'aile)
        Chapitre("ondes", 15, "ondes", "Célestes", Ondes.IDS, null, "antenne_miniature", "maitre_des_ondes", monde = true),
        // le sixième : la Guilde des Bâtisseurs Libres (Guilde.kt), l'open source et le DIY ; lieu guilde/
        Chapitre("guilde", 16, "guilde", "Constructs", Guilde.IDS, null, "boite_a_outils", "batisseur_libre", monde = true),
        // le septième : l'Observatoire de l'IA (Observatoire.kt), aucune vraie IA ; lieu observatoire/
        Chapitre("observatoire", 17, "observatoire", "Célestes", Observatoire.IDS, null, "loupe_de_detective", "chef_des_robots", monde = true),
        // le huitième : la Salle des Données (Donnees.kt), sur sa propre collection ; lieu donnees/
        Chapitre("donnees", 18, "donnees", "Abyssaux", Donnees.IDS, null, "boulier", "savant_des_donnees", monde = true),
        // le neuvième : la Forge (Forge.kt), la programmation ; lieu forge/ (l'ancien « atelier » du tronc est la petite forge)
        Chapitre("forge", 19, "forge", "Constructs", Forge.IDS, null, "marteau_de_forge", "maitre_de_la_forge", monde = true),
        // le dixième : l'Atelier (Atelier.kt), le robot simulé ; chapitre et lieu robots/ (l'aile « atelier » existe déjà)
        Chapitre("robots", 20, "robots", "Constructs", Atelier.IDS, null, "robot_miniature", "roboticien", monde = true),
        // le onzième : la Bibliothèque du Temps (Temps.kt), git avec le petit git de l'appli (PetitGit.kt) ; lieu temps/
        Chapitre("temps", 21, "temps", "Constructs", Temps.IDS, null, "pendule", "archiviste_du_temps", monde = true),
        // le douzième : le Poste de Contrôle (Controle.kt), l'administration système en lecture seule ; lieu controle/
        Chapitre("controle", 22, "controle", "Constructs", Controle.IDS, null, "pupitre", "admin_du_poste", monde = true),
        // le Sommet (Sommet.kt) : Expert++, ouvert par 3 mondes au palier 3 ; lieu sommet/
        Chapitre("sommet", 23, "sommet", null, Sommet.IDS, null, "piolet", "maitre_du_sommet", monde = true),
    )
    val MONDES = CHAPITRES.filter { it.monde }.map { it.piece }
    val PAR_CHAP = CHAPITRES.associateBy { it.id }
    val AILES = CHAPITRES.filter { it.n in 3..9 }.map { it.id }

    fun chapitreDeLecon(lid: String) = CHAPITRES.firstOrNull { lid in it.lecons }
    fun chapitreDePiece(p: String) = CHAPITRES.firstOrNull { it.piece == p }

    // ---------------------------------------------------------------- textes
    /** Le palier de vocabulaire de la partie en cours (mis à jour par leconCourante, comme lecons.PALIER sur PC). */
    @Volatile var palier = 0

    /** La clé propre au téléphone si elle existe (hista.x pour hist.x, qua.x pour qu.x, cartea.x pour carte.x). */
    fun cle(k: String): String {
        val i = k.indexOf('.')
        if (i <= 0) return k
        val a = k.substring(0, i) + "a" + k.substring(i)
        return if (k.substring(0, i) in setOf("hist", "qu", "carte") && Langue.existe(a)) a else k
    }

    /** Un texte de leçon ou de l'histoire, avec le jargon du palier ({dossier}, {processus}…) et le nom des pièces ({piece}). */
    fun tx(c: String?, params: Map<String, String> = emptyMap(), p: Int = palier): String {
        if (c.isNullOrEmpty()) return ""
        if (c.startsWith("hist.cr")) AccordSphinx.texte(c)?.let { return it }
        if (c.startsWith("hist.cr2.") || c.startsWith("hist.cr3."))
            CartesSphinx.texte(c)?.let { return it }
        if (Shell.educatif && (Langue.courante == "fr" || Langue.courante == "en")) {
            val fr = Langue.courante == "fr"
            TourSimulee.texte(c, fr)?.let { return it }
            when (c) {
                "hist.som7.0.bravo" -> return if (fr) "Le jeu compte tes actions. Explore le registre, l’éboulis et la porte dans ctf/." else "The game counts your actions. Explore the log, rockslide and door in ctf/."
                "hist.som7.6.dit" -> return if (fr) "Découvre trois exercices choisis pour ta partie." else "Discover three exercises chosen for your game."
                "hist.som7.6.bravo" -> return if (fr) "Ces défis restent dans ta partie. Lire la liste ne donne aucune médaille." else "These challenges stay in your game. Reading the list earns no medals."
                "hist.som7.8.dit" -> return if (fr) "Consulte ton record en actions et tes résultats d’entraînement." else "Check your action record and your training results."
                "hist.som7.8.bravo" -> return if (fr) "Tu as atteint le Sommet ! Ton piolet et ton titre sont dans ta collection." else "You reached the Summit! Your ice axe and title are in your collection."
                "hist.ct5.3.dit" -> return if (fr) "Relis la situation avec controle cron. Écris les cinq champs entre guillemets. Rien ne sera lancé." else "Read the task again with controle cron. Put the five fields in quotes. Nothing will run."
                "hist.ct6.t0.dit" -> return if (fr) "Lis la version d’Android du poste fictif." else "Read the Android version of the simulated station."
                "hist.ct6.1.dit" -> return if (fr) "Quel système utilise le poste ? Remplace ? par le nom du système, sans le numéro de version." else "Which system does the station use? Replace ? with its name, without the version number."
                "hist.ct6.11.dit" -> return if (fr) "Choisis un nom fictif en minuscules pour un membre de l’équipage. Seul le registre du jeu changera." else "Choose a fictional lowercase crew name. Only the game roster will change."
                "hist.ct8.6.dit" -> return if (fr) "Relis les quatre colis avec controle construire. Pose chaque besoin avant le colis qui l’utilise." else "Review the four packages with controle construire. Place each dependency before the package that needs it."
                "hist.ct8.14.dit" -> return if (fr) "Relis les cartes avec controle rayons. Remplace les cinq ? par les lettres correspondantes." else "Read the cards again with controle rayons. Replace the five ? marks with the matching letters."
                "hist.ct7.2.dit" -> return if (fr) "Relis controle ps. Remplace ? par le numéro d’un suspect fictif à la fois. Garde le veilleur !" else "Review controle ps. Replace ? with one simulated suspect ID at a time. Keep the guard!"
                "hist.ondes.debut" -> return if (fr) "Sur la falaise du Port, la Tour des Ondes s’illumine. Tout est simulé, du quartier aux avions !" else "Above the Port, the Tower of Waves lights up. Everything from the neighbourhood to the planes is simulated!"
                "hist.on0.2.adulte", "hist.on3.3.adulte", "hist.on3.3.bravo" -> return OndesSimulees.confidentialite()
                "hist.on3.3.dit" -> return if (fr) "Découvre les radios d’un téléphone imaginaire." else "Explore the radios of an imaginary phone."
                "hist.at4.6.dit", "hist.at4.6.adulte" -> return if (fr) "Après edite cerveau.sh, écris deux actions (avance ou droite). D’abord devant un obstacle à moins de 10 cm, puis quand la voie est libre." else "After edite cerveau.sh, enter two actions (avance = forward, droite = right). First for an obstacle under 10 cm, then for a clear path."
                "hist.at7.7.dit", "hist.at7.7.bravo" -> return if (fr) "La lampe du robot s’allume uniquement sur le dessin." else "Only the robot’s picture lights up."
                "hist.at7.8.dit", "hist.at7.8.bravo" -> return if (fr) "Imagine le moteur du robot qui vibre pendant 300 millisecondes." else "Imagine the robot motor vibrating for 300 milliseconds."
                "hist.at7.9.dit", "hist.at7.9.bravo" -> return if (fr) "Lis la charge fictive du robot. Quand devra-t-il se recharger ?" else "Check the robot’s simulated battery. When will it need to recharge?"
                "hist.fo4.8.dit" -> return if (fr) "Retrouve ton plan. Combien de pas faut-il pour aller de C à X ?" else "Preview your map. How many steps lead from C to X?"
                "hist.fo4.8.bravo", "hist.fo4.8.adulte" -> return if (fr) "Termina calcule le chemin le plus court entre les murs." else "Termina calculates the shortest path between the walls."
                "hist.fo5.7.bravo" -> return if (fr) "Retrouve ton jeu sur la carte de la Forge." else "Find your game on the Forge map."
                "hist.fo6.10.dit" -> return if (fr) "Allume la lanterne fictive de la Forge pour lire ta page." else "Light the simulated Forge lantern to read your page."
                "hist.fo6.10.bravo", "hist.fo6.10.adulte" -> return if (fr) "Le serveur du jeu est simulé. Aucun port réseau ne s’ouvre." else "This game simulates a server. No network port opens."
                "hist.fo6.7.bravo", "hist.fo6.7.adulte" -> return if (fr) "La lanterne renvoie le texte de ta page. Compare avec cat !" else "The lantern returns your page text. Compare it with cat!"
                "hist.fo6.11.bravo" -> return if (fr) "La lanterne ne répond plus dans le jeu." else "The game lantern no longer responds."
                "hist.fo7.0.bravo", "hist.fo7.1.bravo", "hist.fo7.1.adulte" -> return if (fr) "Cette photo du jeu cache des renseignements fictifs." else "This game photo hides some made-up details."
                "hist.forge.fin" -> return if (fr) "Tu as construit un donjon, écrit une page et protégé les secrets d’une photo. Bravo !" else "You built a dungeon, wrote a page and protected a photo’s secrets. Well done!"
                "hist.atelier.debut" -> return if (fr) "Bzzt ! Les Constructs t’attendent à la petite forge. Écris une recette, fais-la répéter, puis dessine un chemin vers la sortie." else "Bzzt! The Constructs are waiting at the little forge. Write a recipe, make it repeat, then draw a path to the exit."
                "hist.meuble.plan" -> return if (fr) "📐 PLAN DES CONSTRUCTS\n1. Écris et relis une recette.\n2. Essaie une fonction, une boucle et une condition.\n3. Modifie la carte et les points de vie avec edite, puis vérifie avec apercu." else "📐 THE CONSTRUCTS’ PLAN\n1. Write and read a recipe.\n2. Try a function, a loop and a condition.\n3. Change the map and life points with edite, then check with apercu."
                "hist.atelier0.1.bravo" -> return if (fr) "D’abord la recette, ensuite la boucle, enfin ta carte. À toi !" else "First the recipe, then the loop, then your map. Your turn!"
                "hist.atelier.fin" -> return if (fr) "Bzzt ! Les Constructs applaudissent avec leurs pinces. Ta recette fonctionne et ta carte mène à la sortie !" else "Bzzt! The Constructs clap their claws. Your recipe works and your map leads to the exit!"
                "lec.scripts0.1.adulte", "arbre.scripts0.2.bravo" -> return if (fr) "Termina simule la recette sans lancer de programme." else "Termina simulates the recipe without running a program."
                "arbre.scripts1.0.dit" -> return if (fr) "Ajoute miam au carnet fictif ~/.tgrc de l’Atelier." else "Add miam to the Workshop’s pretend ~/.tgrc notebook."
                "arbre.scripts1.0.bravo", "arbre.scripts1.0.adulte" -> return if (fr) "Relis la fonction avec cat carnet.txt. Elle reste dans ta partie." else "Read the function with cat carnet.txt. It stays in your save."
                "arbre.createur0.0.bravo", "arbre.createur0.0.adulte" -> return if (fr) "apercu prépare une carte et ses réglages dans le dossier virtuel jeu." else "apercu prepares a map and settings in the virtual jeu folder."
                "arbre.createur1.0.dit", "arbre.createur1.0.adulte" -> return if (fr) "Tape edite carte.txt puis suis l’exemple pour changer une case. Garde la sortie accessible." else "Type edite carte.txt and follow the example to change a tile. Keep the exit reachable."
                "arbre.createur2.0.dit" -> return if (fr) "Tape edite reglages.txt puis suis l’exemple pour changer la vie." else "Type edite reglages.txt and follow the example to change your life points."
                "hist.sm3.2.dit" -> return if (fr) "Utilise le mot fictif Pixel. Tape machines interrupteurs Pixel." else "Use the pretend name Pixel. Type machines interrupteurs Pixel."
                "hist.cit7.0.bravo" -> return if (fr) "La colonne PID donne le numéro de chaque fantôme du jeu." else "The PID column gives the number of each ghost in the game."
                "hist.cit7.1.bravo" -> return if (fr) "Les deux fantômes ont disparu du tableau fictif." else "Both ghosts have left the simulated board."
                "hist.cit15.1.dit" -> return if (fr) "Repère les deux drapeaux du jeu dans la boîte fictive. Ne saisis jamais de vrai mot de passe." else "Find both game flags in the imaginary box. Never type a real password."
                "hist.cit15.4.dit" -> return if (fr) "Remplace le drapeau du pont-levis par le symbole du jeu." else "Replace the drawbridge flag with the game symbol."
                "hist.cit15.4.bravo" -> return if (fr) "Seul le gardien peut lire et modifier la carte. L’ancien drapeau ne fonctionne plus." else "Only the guard can read and edit the card. The old flag no longer works."
                "hist.cit12.0.bravo" -> return if (fr) "128 lignes, une créature par ligne. Voilà notre liste de jeu !" else "128 lines, one creature per line. That’s our game list!"
                "hist.cit12.0.adulte" -> return if (fr) "wc -l compte les fins de ligne du lexique fictif." else "wc -l counts line endings in the fictional list."
                "hist.cit12.1.bravo", "hist.cit12.1.adulte" -> return if (fr) "Quatre noms différents. Ta partie reproduit ce tirage pour que tu puisses le relire. Ne le réutilise jamais comme mot de passe." else "Four different names. Your game repeats the draw so you can read it again. Never use it as a password."
                "hist.cit12.2.dit" -> return if (fr) "Compare les exemples de la Citadelle. N’ajoute aucun mot à la commande." else "Compare the Citadel examples. Do not add any words to the command."
                "hist.cit12.2.bravo" -> return t("cit.force.jamais")
                "hist.cit12.2.adulte" -> return if (fr) "Le jeu compare des exemples fictifs. Il ne mesure la sécurité d’aucun secret personnel." else "The game compares fictional examples. It never evaluates a personal secret."
                "hist.cit10.1.bravo" -> return if (fr) "La copie est dans le coffre fictif. La lettre originale reste lisible." else "The copy is in the imaginary safe. The original letter is still readable."
                "hist.cit10.2.bravo" -> return if (fr) "Cette clé d’exemple laisse le coffre fermé. La lettre est intacte." else "This sample key leaves the safe locked. The letter is intact."
                "hist.cit10.1.adulte", "hist.cit10.2.adulte" -> return if (fr) "Le jeu simule le coffre sans chiffrer de données. Utilise uniquement les exemples du jeu." else "The game simulates a safe without encrypting data. Use only the examples in the game."
                "hist.cit11.1.adulte" -> return if (fr) "Le phare répond hors ligne. En cas de doute, vérifie le message auprès d’une personne de confiance sans suivre son lien." else "The lighthouse replies offline. If unsure, check with someone you trust without following the message link."
                "hist.cit7.1.dit" -> return if (fr) "Remplace ? par les deux PID du jeu séparés par un espace. Relis citadelle ps si besoin." else "Replace ? with the two game IDs separated by a space. Read citadelle ps again if needed."
                "hist.dn3.2.dit" -> return if (fr) "Remplace les deux ? par le nom mal écrit puis le bon. Sans g, seule la première faute de chaque ligne change." else "Replace the two ? marks with the typo and the correct name. Without g, only the first match on each line changes."
                "hist.dn4.6.dit" -> return if (fr) "Relis cat attaques.txt. Pour dix valeurs triées, calcule la moyenne de la 5e et de la 6e." else "Read cat attaques.txt. For ten sorted values, average the fifth and sixth."
                "hist.dn6.0.bravo" -> return if (fr) "collection.db simule deux tables avec des lignes et des colonnes." else "collection.db simulates two tables with rows and columns."
                "hist.dn6.0.dit", "hist.dn6.0.adulte" -> return if (fr) "Prépare deux tables simulées avec la collection d’exemple. Les requêtes restent dans le jeu." else "Prepare two simulated tables from the sample collection. Queries stay inside the game."
                "hist.dn1.0.dit" -> return if (fr) "Range la collection d’exemple dans collection.csv." else "Save the sample collection in collection.csv."
                "hist.coeur1.1.dit" -> return if (fr) "Reviens avec cd ~/terrain_terminagotchi. Assemble les fragments dans l’ordre avec cat et >." else "Go back with cd ~/terrain_terminagotchi. Join the fragments in order with cat and >."
                "hist.cit16.0.dit" -> return if (fr) "Quelle porte du phare écoute dans le jeu ?" else "Which lighthouse port is listening in the game?"
                "hist.cit16.0.adulte" -> return if (fr) "Aucun port réel n’est consulté. LISTEN indique une porte fictive en écoute." else "No real port is checked. LISTEN marks a fictional listening port."
                "hist.cit16.2.dit" -> return if (fr) "Suis les pistes du tableau. Après chaque réparation, relis citadelle tableau." else "Follow the hints on the board. After each repair, read citadelle tableau again."
                "hist.port7.0.dit" -> return if (fr) "Quelles portes le phare simule-t-il ? `ss -tln`" else "Which ports does the lighthouse simulate? `ss -tln`"
                "hist.port7.0.adulte" -> return if (fr) "Tout est simulé. Aucun port réel ne s’ouvre." else "This is a simulation. No real port opens."
                "hist.port9.4.dit" -> return if (fr) "Dans `port guide racine … feu`, remplace … par les étapes de la carte en évitant roche." else "In `port guide racine … feu`, replace … with stops on the map, avoiding roche."
                "hist.port11.3.dit" -> return if (fr) "Dans `port sceau ?`, remplace ? par le numéro du bon sceau (1 à 4)." else "In `port sceau ?`, replace ? with the correct seal number (1 to 4)."
            }
        }
        val d = HashMap(Mots.termes(p))
        for ((k, v) in params) d[k] = if (k == "piece") Maison.nomPiece(v) else v
        return Langue.remplir(Langue.modele(cle(c)), d)
    }

    fun dire(jeu: Jeu, c: String, vararg p: Pair<String, Any?>): String =
        tx(c, p.associate { it.first to (it.second?.toString() ?: "") }, Mots.palier(jeu))

    fun nomChapitre(cid: String) = t(cle("hist.$cid.titre"))

    // ---------------------------------------------------------------- les leçons de l'histoire
    private fun r(p: String) = Regex(p, RegexOption.IGNORE_CASE)
    private const val LS = "^(ls|dir|gci|get-childitem)\\b"
    private const val LIRE = "^(cat|type|gc|get-content|less|more|head|tail)\\b"

    /** Une étape nouvelle : textes hist.<leçon>.<i>.dit / .bravo. */
    private fun n(lid: String, i: Int, cmd: String, re: String? = null, fs: ((Jeu) -> Boolean)? = null, ou: String? = null,
                  ici: String? = null, exact: Boolean = false, expert: Boolean = false, astuce: String? = null, cree: String? = null,
                  params: Map<String, String> = emptyMap(), depuis: String? = null) =
        Etape("hist.$lid.$i.dit", cmd, "hist.$lid.$i.bravo", re?.let { r(it) }, fs, astuce, cree, ou, ici, exact, expert, params,
            depuis = depuis)

    /** Une étape propre au téléphone : textes hista.<leçon>.<i>.dit / .bravo. */
    private fun a(lid: String, i: Int, cmd: String, re: String) = Etape("hista.$lid.$i.dit", cmd, "hista.$lid.$i.bravo", r(re))

    private fun entree(piece: String) = Etape("hist.entree.dit", "cd ~/terrain_terminagotchi/$piece", "hist.entree.bravo",
        ici = piece, params = mapOf("piece" to piece))

    val FRAGMENTS = listOf("coeur/.porte_secrete/fragment_1.txt", "grenier/fragment_2.txt", "tour/fragment_3.txt")

    /** Toutes les leçons (catalogue du téléphone + celles de l'histoire), par identifiant. */
    fun catalogue(jeu: Jeu): Map<String, Lecon> {
        val base = LinkedHashMap<String, Lecon>()
        jeu.lecons.forEachIndexed { i, l -> base["t$i"] = l }
        for ((b, br) in jeu.branches) br.lecons.forEachIndexed { i, l -> base["$b$i"] = l }
        fun ref(lid: String, i: Int) = base[lid]!!.etapes[i]
        val nouvelles = linkedMapOf(
            "reveil1" to Lecon("hist.reveil1.titre", null, 1, listOf(
                n("reveil1", 0, "cd terrain_terminagotchi", ici = ""),
                n("reveil1", 1, "ls", re = LS, ou = ""),
                n("reveil1", 2, "cd vestibule", ici = "vestibule"),
                n("reveil1", 3, "ls", re = LS, ou = "vestibule"),
            )),
            // « Voyage jusqu'à la Racine » (G-33) : le Terminaworld est tout le système de fichiers (simulé, Racine.kt)
            "racine" to Lecon("hist.racine.titre", null, 1, listOf(
                n("racine", 0, "cd /", ici = "/"),
                n("racine", 1, "ls", re = LS, ou = "/"),
                n("racine", 2, "pwd", re = "^(pwd|get-location|gl)\\b", ou = "/"),
                n("racine", 3, "cd ~", ici = Racine.HOME, params = mapOf("chemin" to Racine.HOME)),
                n("racine", 4, "cd ${Racine.HOME}/terrain_terminagotchi/vestibule", ici = "vestibule"),
            )),
            "nid0" to Lecon("lec.t1.titre", "Bâtisseur", 1, listOf(
                n("nid0", 0, "cd ..", ici = "", exact = true, depuis = "vestibule"),
                ref("t1", 2),
                n("nid0", 2, "touch nid/lit.txt", fs = { File(it.terrain, "nid/lit.txt").isFile }, cree = "nid/lit.txt"),
            )),
            // une pièce en trop : démolir une pièce vide (rmdir), puis la broyeuse pour une pièce pleine (rm -r)
            "debarras" to Lecon("hist.debarras.titre", null, 1, listOf(
                n("debarras", 0, "mkdir debarras", fs = { debarras(it) != null }, cree = "debarras"),
                n("debarras", 1, "rmdir debarras", fs = { debarras(it) == null }),
                n("debarras", 2, "rm -r vieille_cabane", fs = { !File(it.terrain, "vieille_cabane").exists() && it.terrain.isDirectory }),
            )),
            "nid1" to Lecon("lec.t2.titre", null, 1, listOf(ref("t2", 0), ref("t2", 1))),
            // mini-leçon « pont » (G-05) : les passages secrets (ls -a) juste avant l'ouverture de l'exploration
            "secrets" to Lecon("hist.secrets.titre", null, 1, listOf(
                n("secrets", 0, "ls -a", re = Verif.LS_A, ou = ""),
                n("secrets", 1, "cat .mot_secret.txt", re = "$LIRE.*\\.mot_secret", ou = ""),
            )),
            // pas de tree sur le téléphone : ls -R montre le plan
            "grenier0" to Lecon("hist.grenier0.titre", "Explorateur", 1, listOf(
                entree("grenier"),
                n("grenier0", 1, "ls -R", re = "^(tree|ls(\\s+-\\w+)*\\s+-\\w*R)\\b"),
                n("grenier0", 2, "mv fouillis/ours_en_peluche.txt ../nid/", fs = { File(it.terrain, "nid/ours_en_peluche.txt").isFile },
                    cree = "nid/ours_en_peluche.txt"),
            )),
            // pas de sudo sur le téléphone : id montre les clubs (les groupes) de l'utilisateur
            "cave0" to Lecon("hist.cave0.titre", null, 1, listOf(entree("cave"), ref("systeme0", 0), ref("systeme0", 1))),
            // « Les lieux du gardien » (G-33) : la salle des règles, l'armurerie, les archives, en lecture seule
            "gardien" to Lecon("hist.gardien.titre", null, 1, listOf(
                n("gardien", 0, "cat /etc/hostname", re = "^((cat|head|tail|more|less)\\b.*/etc/hostname|hostname\\b)"),
                n("gardien", 1, "ls /bin", re = "^ls\\b.*/(usr/)?s?bin\\b"),
                n("gardien", 2, "ls /var/log", re = "^ls\\b.*/var/log"),
                Etape("hist.gardien.3.dit", "ls -l /etc/hostname", "hista.gardien.3.bravo", r(Verif.LS_L + ".*/etc/"),
                    adulteCle = "hista.gardien.3.adulte"),
            )),
            "biblio0" to Lecon("hist.biblio0.titre", null, 1, listOf(
                entree("bibliotheque"),
                n("biblio0", 1, "find . -name \"*abysses*\"", re = "^(find|get-childitem|gci|dir)\\b.*abyss"),
                n("biblio0", 2, "cat etagere_c/coin_poussiereux/livre_des_abysses.txt",
                    re = "^(less|more|cat|type|gc|get-content|head|tail)\\b.*abysses"),
            )),
            "biblio1" to Lecon("hist.biblio1.titre", "Inspecteur", 1, listOf(
                ref("t2", 2),
                n("biblio1", 1, "head -n 3 etagere_c/coin_poussiereux/livre_des_abysses.txt", re = "^(head|get-content|gc)\\b.*abysses"),
                n("biblio1", 2, "wc -l etagere_c/coin_poussiereux/livre_des_abysses.txt", re = "^(wc\\b|get-content.*measure-object|gc.*measure)"),
                n("biblio1", 4, "cat etagere_c/coin_poussiereux/livre_des_abysses.txt | grep Abyssor",
                    re = "\\|\\s*(grep|select-string|sls|findstr)\\b.*abyssor"),   // le premier vrai tuyau
                n("biblio1", 3, "grep -rn TRESOR .", re = "^(grep\\s+-\\w*r|select-string|sls)\\b.*tresor", expert = true),
            )),
            "machines0" to Lecon("hist.machines0.titre", null, 1, listOf(
                entree("salle_des_machines"),
                n("machines0", 1, "free -h", re = "^free\\b"),
                n("machines0", 2, "du -sh *", re = "^(du|get-childitem|gci|dir)\\b", ou = "salle_des_machines"),
                n("machines0", 3, "rm vieux_carton.bin", fs = {
                    PosteSimule.cartonRange(it) }),
            )),
            "dortoir0" to Lecon("hist.dortoir0.titre", "Vigie", 1, listOf(entree("dortoir"), ref("systeme0", 2))),
            // pas de sleep &, jobs ni kill sur le téléphone (même limite que la famille Processus : ps et date)
            "dortoir1" to Lecon("hista.dortoir1.titre", "Chasseur", 1, listOf(
                a("dortoir1", 0, "ps -A | wc -l", "^(ps|top)\\b.*\\|\\s*wc\\b"),
                a("dortoir1", 1, "date", "^date\\b"),
            )),
            "atelier0" to Lecon("hist.atelier0.titre", null, 1, listOf(
                entree("atelier"),
                n("atelier0", 1, "cat plan_de_travail.txt", re = "$LIRE.*plan_de_travail"),
            )),
            "tour0" to Lecon("lec.reseau0.titre", "Radar", 1, listOf(
                entree("tour"),
                Etape("lec.reseau0.0.dit", "ping -c 3 example.com", "lec.reseau0.0.bravo", r("^ping -c 3 example[.]com$")),
                Etape("lec.reseau0.1.dit", "ifconfig", "lec.reseau0.1.bravo", r("^ifconfig$")),
            )),
            // pas de curl, nslookup ni ssh sur le téléphone : le nom de la maison, puis le navigateur comme facteur
            "tour1" to Lecon("lec.reseau1.titre", "Facteur", 1, listOf(
                a("tour1", 0, "hostname", "^hostname\\b"),
                a("tour1", 1, "web example.com", "^web example[.]com$"),
            )),
            "coeur0" to Lecon("hist.coeur0.titre", null, 1, listOf(
                entree("coeur"),
                n("coeur0", 1, "rev message_brouille.txt", re = "(^|\\s)rev\\b.*message"),
                n("coeur0", 2, "ls -a", re = Verif.LS_A, ou = "coeur"),
                n("coeur0", 3, "cd .porte_secrete", ici = "coeur/.porte_secrete"),
            )),
            "coeur1" to Lecon("hist.coeur1.titre", null, 1, listOf(
                n("coeur1", 0, "find ~/terrain_terminagotchi -name \"fragment*\"", re = "^(find|get-childitem|gci|dir)\\b.*fragment"),
                n("coeur1", 1, "cat coeur/.porte_secrete/fragment_1.txt grenier/fragment_2.txt tour/fragment_3.txt > coeur/coeur_repare.txt",
                    fs = { repare(it) }, cree = "coeur/coeur_repare.txt"),
                n("coeur1", 2, "chmod 444 coeur/coeur_repare.txt", fs = { repare(it) && DocumentsJeu.protege(it) }),
            )),
            "coeur2" to Lecon("hist.coeur2.titre", "Héros", 1, listOf(
                n("coeur2", 0, "cat coeur/.porte_secrete/abyssor_dort.txt", re = "$LIRE.*abyssor"),
                n("coeur2", 1, "grep -rl ABYSSOR ~/terrain_terminagotchi | wc -l", re = "(grep|select-string|sls)\\b.*abyssor"),
                n("coeur2", 2, "echo ? > coeur/reponse.txt", fs = { reponse(it) }),
            )),
        )
        // les étapes en plus pour les experts (niveau 10 et plus) dans les leçons reprises telles quelles
        val expert = mapOf("t4" to listOf(n("t4", 3, "cp -r grenier/fouillis grenier/fouillis_secours",
            fs = { File(it.terrain, "grenier/fouillis_secours").isDirectory }, expert = true)))
        val tout = LinkedHashMap<String, Lecon>()
        for ((k, l) in base) tout[k] = expert[k]?.let { Lecon(l.titreCle, l.skill, l.niveau, l.etapes + it) } ?: l
        tout.putAll(nouvelles)
        tout.putAll(Port.lecons(jeu))
        tout.putAll(Citadelle.lecons(jeu))
        tout.putAll(Crypte.lecons(jeu))
        tout.putAll(Machines.lecons(jeu))
        tout.putAll(Ondes.lecons(jeu))
        tout.putAll(Guilde.lecons(jeu))
        tout.putAll(Observatoire.lecons(jeu))
        tout.putAll(Donnees.lecons(jeu))
        tout.putAll(Forge.lecons(jeu))
        tout.putAll(Atelier.lecons(jeu))
        tout.putAll(Sommet.lecons(jeu))
        tout.putAll(Temps.lecons(jeu))
        tout.putAll(Controle.lecons(jeu))
        return tout
    }

    fun lecon(jeu: Jeu, lid: String): Lecon? = jeu.catalogue[lid]

    /** Le débarras de la leçon « Une pièce en trop » (dans la grande salle ou dans le nid), ou null. */
    fun debarras(jeu: Jeu): File? =
        listOf(File(jeu.terrain, "debarras"), File(jeu.terrain, "nid/debarras")).firstOrNull { it.isDirectory }

    // ---------------------------------------------------------------- l'état
    private fun liste(o: JSONObject, k: String) = Quetes.liste(o, k)
    private fun mettre(o: JSONObject, k: String, l: List<String>) { o.put(k, JSONArray(l)) }
    private fun ajouter(o: JSONObject, k: String, v: String) { val l = liste(o, k); if (v !in l) { l.add(v); mettre(o, k, l) } }

    fun h(jeu: Jeu): JSONObject {
        val o = jeu.extra.optJSONObject("histoire")
        if (o == null || !o.has("v")) migrer(jeu)
        val h = jeu.module("histoire")
        if (!h.has("chap")) h.put("chap", "reveil")
        for (k in listOf("faits", "ailes", "ouverts", "meubles", "suggere")) if (!h.has(k)) h.put(k, JSONArray())
        for (k in listOf("pas", "carnet")) if (!h.has(k)) h.put(k, JSONObject())
        if (!h.has("born")) h.put("born", System.currentTimeMillis() / 1000)
        if (h.optInt("v", 1) < 2) versionV2(jeu, h)
        if (h.optInt("v", 1) < 3) versionV3(h)
        if (h.optInt("v", 1) < 4) versionV4(h)
        return h
    }

    /** Sauvegarde v3 → v4 : « Voyage jusqu'à la Racine » finit le chapitre 1, « Les lieux du gardien » le chapitre 4. Un
     *  chapitre déjà fini les compte comme faites ; une partie en plein chapitre les fera à la fin. */
    private fun versionV4(h: JSONObject) {
        h.put("v", 4)
        if ("reveil" in liste(h, "ailes")) ajouter(h, "faits", "racine")
        if ("cave" in liste(h, "ailes")) ajouter(h, "faits", "gardien")
    }

    /** Sauvegarde v2 → v3 : la mini-leçon « passages secrets » (secrets) finit le chapitre 2. Un chapitre 2 déjà fini
     *  la compte comme faite ; une partie en plein chapitre 2 la fera à la fin. */
    private fun versionV3(h: JSONObject) {
        h.put("v", 3)
        if ("nid" in liste(h, "ailes")) ajouter(h, "faits", "secrets")
    }

    /**
     * Sauvegarde v1 → v2 : la leçon « Une pièce en trop » (debarras) arrive entre le nid (nid0) et le garde-manger
     * (nid1). Le chapitre 2 déjà fini la compte comme faite ; une partie en plein garde-manger le garde (son étape
     * est rangée pour après le débarras) ; une partie en plein nid0 continue nid0 à la même étape.
     */
    private fun versionV2(jeu: Jeu, h: JSONObject) {
        h.put("v", 2)
        val f = liste(h, "faits")
        if ("debarras" in f) return
        if ("nid1" in f || "nid" in liste(h, "ailes")) { ajouter(h, "faits", "debarras"); return }
        if ("nid0" in f && h.optString("chap") == "nid") {
            if (jeu.etape > 0) h.getJSONObject("pas").put("nid1", jeu.etape)
            jeu.etape = 0
        }
    }

    fun faits(jeu: Jeu) = liste(h(jeu), "faits")
    fun ailes(jeu: Jeu) = liste(h(jeu), "ailes")
    fun chap(jeu: Jeu): String? = h(jeu).let { if (it.isNull("chap")) null else it.optString("chap").ifEmpty { null } }
    private fun mettreChap(jeu: Jeu, c: String?) { h(jeu).put("chap", c ?: JSONObject.NULL) }

    /** La graine des meubles et des quêtes de cette partie (comme f"{partie}:{born}" sur PC). */
    fun graine(jeu: Jeu) = "${jeu.partie.ifEmpty { "1" }}:${h(jeu).optLong("born")}"

    fun fini(jeu: Jeu, cid: String) = cid in ailes(jeu)
    fun nbAiles(jeu: Jeu) = ailes(jeu).count { it in AILES }

    /** Le chapitre peut être joué (ou rejoué) maintenant. */
    fun ouvert(jeu: Jeu, cid: String): Boolean = when (cid) {
        !in PAR_CHAP -> false
        "reveil" -> true
        "nid" -> fini(jeu, "reveil")
        "coeur" -> nbAiles(jeu) >= AILES_POUR_LE_COEUR
        else -> if (PAR_CHAP[cid]?.monde == true) mondeOuvert(jeu, cid) else fini(jeu, "nid")
    }

    /** Un monde du Carrefour : ses prérequis du tronc commun (programme.json), monde par monde. */
    fun mondeOuvert(jeu: Jeu, cid: String) = when (cid) { "citadelle" -> Citadelle.ouvert(jeu); "crypte" -> Crypte.ouvert(jeu)
        "machinerie" -> Machines.ouvert(jeu); "ondes" -> Ondes.ouvert(jeu); "guilde" -> Guilde.ouvert(jeu); "observatoire" -> Observatoire.ouvert(jeu)
        "donnees" -> Donnees.ouvert(jeu); "forge" -> Forge.ouvert(jeu)
        "robots" -> Atelier.ouvert(jeu); "sommet" -> Sommet.ouvert(jeu); "temps" -> Temps.ouvert(jeu); "controle" -> Controle.ouvert(jeu)
        else -> Port.ouvert(jeu) }
    fun mondeManque(jeu: Jeu, cid: String) = when (cid) { "citadelle" -> Citadelle.manque(jeu); "crypte" -> Crypte.manque(jeu)
        "machinerie" -> Machines.manque(jeu); "ondes" -> Ondes.manque(jeu); "guilde" -> Guilde.manque(jeu); "observatoire" -> Observatoire.manque(jeu)
        "donnees" -> Donnees.manque(jeu); "forge" -> Forge.manque(jeu)
        "robots" -> Atelier.manque(jeu); "sommet" -> Sommet.manque(jeu); "temps" -> Temps.manque(jeu); "controle" -> Controle.manque(jeu)
        else -> Port.manque(jeu) }

    /** La pièce existe dans la maison de cette partie (sa porte a été posée). */
    fun pieceOuverte(jeu: Jeu, p: String): Boolean {
        if (p == "vestibule") return fini(jeu, "reveil") || (chap(jeu) == "reveil" && "t0" in faits(jeu))
        val c = chapitreDePiece(p) ?: return false
        if (p == "nid") return fini(jeu, "reveil")
        return ouvert(jeu, c.id)
    }

    /** XP qu'une leçon finie a donnée au moins (20 à la fin, + 5 par étape avant la dernière), et un chapitre fini. */
    const val XP_LECON_SURE = 20
    const val XP_CHAPITRE_SUR = 30

    /** L'XP que l'apprentissage seul a forcément donnée : leçons et chapitres finis (jamais la répétition). */
    fun xpAppris(jeu: Jeu) = XP_LECON_SURE * faits(jeu).size + XP_CHAPITRE_SUR * ailes(jeu).size

    /** Le niveau demandé pour voir la leçon. G-04 : jamais plus que le niveau que les leçons et chapitres déjà finis
     *  ont donné ; un enfant qui suit le parcours n'a jamais à « remplir » (seul l'œuf du réveil attend ses premières
     *  commandes). */
    fun niveauRequis(jeu: Jeu, c: Chapitre, i: Int): Int {
        val n = c.niveaux?.let { it[minOf(i, it.size - 1)] }
            ?: minOf(12, 5 + nbAiles(jeu) + i)               // les ailes : la difficulté suit le nombre d'ailes réveillées
        if (c.id == "reveil") return n
        // une évolution qui attend des jours soignés (Satiete.kt) ne bloque jamais une leçon
        return maxOf(1, minOf(n, Regles.niveau(xpAppris(jeu)), Satiete.plafond(jeu)))
    }

    fun etapes(jeu: Jeu, lid: String): List<Etape> =
        lecon(jeu, lid)?.etapes?.filter { !it.expert || jeu.niveau >= NIVEAU_EXPERT } ?: emptyList()

    fun chapitreCourant(jeu: Jeu): Chapitre? {
        val c = PAR_CHAP[chap(jeu)] ?: return null
        return if (ouvert(jeu, c.id) && !fini(jeu, c.id)) c else null
    }

    fun leconId(jeu: Jeu): String? {
        val c = chapitreCourant(jeu) ?: return null
        val f = faits(jeu)
        return c.lecons.firstOrNull { it !in f }
    }

    /** La leçon en cours : son chapitre, ses étapes (filtrées), le niveau demandé, l'étiquette « Leçon 1/2 ». */
    class Courante(val id: String, val chap: Chapitre, val lecon: Lecon, val etapes: List<Etape>, val niveau: Int, val etiquette: String) {
        val titre: String get() = lecon.titre
        val skill: String? get() = lecon.skill
    }

    fun leconCourante(jeu: Jeu): Courante? {
        val lid = leconId(jeu) ?: return null
        val c = chapitreCourant(jeu)!!
        val i = c.lecons.indexOf(lid)
        val l = lecon(jeu, lid) ?: return null
        val st = etapes(jeu, lid)
        if (st.isEmpty()) return null
        if (jeu.etape >= st.size) {
            // filet de sécurité : toutes les étapes sont faites (sauvegarde d'une autre version…) → la leçon se termine
            finirLecon(jeu, Courante(lid, c, l, st, niveauRequis(jeu, c, i), ""))
            return leconCourante(jeu)
        }
        jeu.etape = jeu.etape.coerceIn(0, st.size - 1)
        palier = Mots.palier(jeu)
        return Courante(lid, c, l, st, niveauRequis(jeu, c, i), t("hist.etiquette", "i" to i + 1, "total" to c.lecons.size))
    }

    // ---------------------------------------------------------------- fichiers du terrain
    /** Écrit dans le terrain (jamais ailleurs). Un texte reçoit un retour à la ligne final. */
    fun ecrire(jeu: Jeu, rel: String, contenu: Any, finLigne: Boolean = true): Boolean {
        val f = File(jeu.terrain, rel)
        if (!f.canonicalPath.startsWith(jeu.terrain.canonicalPath + "/")) return false
        return try {
            f.parentFile?.mkdirs()
            if (contenu is ByteArray) f.writeBytes(contenu)
            else { val s = contenu.toString(); f.writeText(if (!finLigne || s.endsWith("\n")) s else s + "\n") }
            true
        } catch (e: Exception) { false }
    }

    fun lire(jeu: Jeu, rel: String): String? {
        val b = try { File(jeu.terrain, rel).readBytes() } catch (e: Exception) { return null }
        if (b.size >= 2 && ((b[0] == 0xFF.toByte() && b[1] == 0xFE.toByte()) || (b[0] == 0xFE.toByte() && b[1] == 0xFF.toByte())))
            return String(b, Charsets.UTF_16)
        return String(b, Charsets.UTF_8)
    }

    /** Personne ne peut plus écrire dans ce fichier (aucun droit w, comme _protected sur PC). */
    fun protege(f: File): Boolean = try {
        f.exists() && java.nio.file.Files.getPosixFilePermissions(f.toPath()).none { it.name.endsWith("_WRITE") }
    } catch (e: Exception) { f.exists() && !f.canWrite() }

    private fun repare(jeu: Jeu) = DocumentsJeu.repare(jeu)

    fun tracesAbyssor(jeu: Jeu) = DocumentsJeu.fichiersAvec(sourcesCoeur(jeu), "ABYSSOR").size

    private fun reponse(jeu: Jeu) =
        DocumentsJeu.sorties(jeu)["coeur/reponse.txt"]?.trim()?.toIntOrNull() == tracesAbyssor(jeu)

    // ---------------------------------------------------------------- les meubles de la maison
    fun inverse(l: String): String {
        val cps = l.codePoints().toArray()
        cps.reverse()
        return String(cps, 0, cps.size)
    }

    fun sourcesCoeur(jeu: Jeu): Map<String,String> {
        val m = linkedMapOf<String,String>(
            "coeur/message_brouille.txt" to dire(jeu, "hist.meuble.message").split("\n").joinToString("\n") { inverse(it) },
            "coeur/.porte_secrete/abyssor_dort.txt" to dire(jeu, "hist.meuble.abyssor"))
        FRAGMENTS.forEachIndexed { i, f -> m[f] = t("hist.meuble.fragment.${i + 1}") }
        val r = Quetes.rnd(jeu, "abyssor")
        val lieux = listOf("grenier/griffure.txt", "cave/griffure.txt", "bibliotheque/etagere_a/griffure.txt",
            "dortoir/griffure.txt", "atelier/griffure.txt", "tour/griffure.txt", "vestibule/griffure.txt")
        val nb = r.randint(3, 6)
        for (f in r.echantillon(lieux, nb)) m[f] = t("hist.meuble.griffure")
        return m
    }

    /** Ce que le jeu pose dans une pièce quand sa porte s'ouvre : {chemin: texte (ou octets)}. */
    fun meubles(jeu: Jeu, p: String): Map<String, Any> = when (p) {
        "vestibule" -> mapOf("vestibule/oeuf_tout_chaud.txt" to dire(jeu, "hist.meuble.oeuf"))
        "grenier" -> linkedMapOf("grenier/fouillis/ours_en_peluche.txt" to dire(jeu, "hist.meuble.ours"),
            "grenier/fouillis/malle/vieille_robe.txt" to dire(jeu, "hist.meuble.robe"),
            "grenier/fouillis/carton/jouet_casse.txt" to dire(jeu, "hist.meuble.jouet"))
        "bibliotheque" -> linkedMapOf("bibliotheque/etagere_a/livre_des_recettes.txt" to dire(jeu, "hist.meuble.recettes"),
            "bibliotheque/etagere_b/livre_des_etoiles.txt" to dire(jeu, "hist.meuble.etoiles"),
            "bibliotheque/etagere_c/coin_poussiereux/livre_des_abysses.txt" to Langue.liste("hist.meuble.abysses").joinToString("\n"))
        "salle_des_machines" -> emptyMap() // Le carton est une entrée virtuelle de la partie.
        "atelier" -> emptyMap()
        "port" -> Port.meubles(jeu)
        "citadelle" -> emptyMap()
        "crypte" -> emptyMap()
        "machines" -> emptyMap()
        "ondes" -> if (Shell.educatif) emptyMap() else Ondes.meubles(jeu)
        "guilde" -> emptyMap()
        "observatoire" -> Observatoire.meubles(jeu)
        "donnees" -> emptyMap()
        "forge" -> Forge.meubles(jeu)
        "robots" -> if (Shell.educatif) emptyMap() else Atelier.meubles(jeu)
        "sommet" -> emptyMap()
        "temps" -> emptyMap<String,Any>()
        "controle" -> emptyMap()
        // la vieille cabane pleine de planches de la leçon « Une pièce en trop » (seulement par BESOINS)
        "nid" -> linkedMapOf("vieille_cabane/planche_1.txt" to dire(jeu, "hist.meuble.planche"),
            "vieille_cabane/planche_2.txt" to dire(jeu, "hist.meuble.planche"),
            ".mot_secret.txt" to dire(jeu, "hist.meuble.mot_secret", "nom" to jeu.nom))
        else -> emptyMap()
    }

    /** fichiers dont une leçon a besoin : remis s'ils disparaissent (tant que l'étape n'est pas passée) */
    private val BESOINS: Map<String, List<Pair<String, Int?>>> = mapOf(
        "reveil1" to listOf("vestibule/oeuf_tout_chaud.txt" to null),
        "debarras" to listOf("vieille_cabane/planche_1.txt" to 2, "vieille_cabane/planche_2.txt" to 2),
        "secrets" to listOf(".mot_secret.txt" to null),
        "grenier0" to listOf("grenier/fouillis/ours_en_peluche.txt" to 2),
        "biblio0" to listOf("bibliotheque/etagere_c/coin_poussiereux/livre_des_abysses.txt" to null),
        "biblio1" to listOf("bibliotheque/etagere_c/coin_poussiereux/livre_des_abysses.txt" to null),
        "port0" to listOf("port/panneau.txt" to null),
        "port2" to listOf("port/annuaire.txt" to null),
    )

    /** Pose les portes des pièces ouvertes et leurs meubles (une fois). Jamais hors du terrain.
     *  Si le terrain a disparu après sa construction, rien n'est fait (Terrain.kt aide à le refaire). */
    fun meubler(jeu: Jeu): List<String> {
        val h = h(jeu)
        val lid = leconId(jeu)
        val T = jeu.terrain
        if (!T.isDirectory) {
            if (lid != "reveil1") return emptyList()
            if (!T.mkdirs() && !T.isDirectory) return emptyList()
        }
        val poses = mutableListOf<String>()
        for (p in Maison.PIECES + "jardin" + MONDES) {
            if (p == "crypte" || p == "nid" || (!pieceOuverte(jeu, p) && !(p == "vestibule" && lid == "reveil1"))) continue
            val d = File(T, p)
            val cle = "piece:$p"
            if (!d.isDirectory) {
                if (!d.mkdirs() && !d.isDirectory) continue
                // la pièce avait disparu (terrain effacé) : ses meubles et ses quêtes pas finies reviennent
                val m = liste(h, "meubles")
                if (m.remove(cle)) mettre(h, "meubles", m)
                val q = Quetes.q(jeu)
                val finies = Quetes.liste(q, "finies")
                q.put("poses", JSONArray(Quetes.liste(q, "poses").filter { it in finies || Quetes.PAR_ID[it]?.piece != p }))
            }
            // La porte est une pièce navigable du décor privé. Son contenu reste virtuel.
            if (p == "coeur" && !java.nio.file.Files.isSymbolicLink(d.toPath())) {
                val porte = File(d, ".porte_secrete")
                if (!porte.exists()) porte.mkdir()
            }
            if (cle !in liste(h, "meubles")) {
                ajouter(h, "meubles", cle)
                for ((rel, contenu) in meubles(jeu, p)) {
                    if (!File(T, rel).exists()) { ecrire(jeu, rel, contenu); poses.add(rel) }
                }
            }
        }
        // les fichiers dont la leçon en cours a besoin
        val besoins = BESOINS[lid]
        if (lid != null && besoins != null) {
            val step = jeu.etape
            val piece = chapitreCourant(jeu)!!.piece
            val tous = HashMap<String, Any>()
            for (p in listOf(piece, "coeur", "grenier", "tour", "vestibule")) if (pieceOuverte(jeu, p) || p == piece) tous.putAll(meubles(jeu, p))
            for ((rel, jusque) in besoins) {
                if ((jusque == null || step < jusque) && !File(T, rel).exists() && rel in tous) {
                    if (lid == "grenier0" && File(T, "nid/ours_en_peluche.txt").exists()) continue
                    ecrire(jeu, rel, tous[rel]!!)
                    poses.add(rel)
                }
            }
        }
        if (lid in Port.IDS) Port.meubler(jeu, lid)          // le Port : le phare s'allume pour les leçons qui le visitent
        if (lid in Citadelle.IDS) Citadelle.meubler(jeu, lid)   // la Citadelle : les attaques fictives au bon moment
        if (lid in Machines.IDS) Machines.meubler(jeu, lid)     // la Salle des Rouages : la photo, la ferme, les ponts des nombres
        if (lid in Ondes.IDS) Ondes.meubler(jeu, lid)           // la Tour des Ondes : le plan, les capteurs d'exemple, les ponts
        if (lid in Guilde.IDS) Guilde.meubler(jeu, lid)         // la Guilde : le petit projet, l'atelier, la fabrique, la fausse clé
        if (lid in Observatoire.IDS) Observatoire.meubler(jeu, lid)   // l'Observatoire : la coupole, l'agent Copieur qui s'emballe
        if (lid in Temps.IDS) Temps.meubler(jeu, lid)             // la Bibliothèque du Temps : le registre, les ponts des nombres
        if (lid in Donnees.IDS) Donnees.meubler(jeu, lid)         // la Salle des Données : le laboratoire, les ponts des nombres
        if (lid in Forge.IDS) Forge.meubler(jeu, lid)             // la Forge : l'enclume, serpent.py, la devinette, la photo d'exemple
        if (lid in Atelier.IDS) Atelier.meubler(jeu, lid)         // l'Atelier : les fichiers du robot, le cerveau d'exemple, les ponts
        if (lid in Sommet.IDS) Sommet.meubler(jeu, lid)           // le Sommet : le refuge, les ponts des nombres
        if (lid in Controle.IDS) Controle.meubler(jeu, lid)       // le Poste de Contrôle : l'entrepôt, le sac, les réveils, les ponts
        return poses
    }

    // ---------------------------------------------------------------- choisir une aile
    /** Commence (ou reprend) un chapitre. Renvoie le message à afficher. */
    fun choisir(jeu: Jeu, cid: String, dit: Boolean = true): String {
        if (cid !in PAR_CHAP) return t("hist.aile.inconnue", "nom" to cid)
        if (fini(jeu, cid)) return t("hist.aile.deja", "chapitre" to nomChapitre(cid))
        if (!ouvert(jeu, cid)) {
            if (cid == "coeur") return t("hist.coeur.ferme", "n" to nbAiles(jeu), "total" to AILES_POUR_LE_COEUR)
            if (PAR_CHAP[cid]?.monde == true) return t("port.ferme", "chapitre" to nomChapitre(cid), "manque" to mondeManque(jeu, cid).joinToString(", "))
            return t("hist.aile.fermee", "chapitre" to nomChapitre(cid))
        }
        val h = h(jeu)
        if (chap(jeu) == cid && chapitreCourant(jeu) != null) return t("hist.aile.en_cours", "chapitre" to nomChapitre(cid))
        leconId(jeu)?.let { h.getJSONObject("pas").put(it, jeu.etape) }          // l'étape atteinte est gardée
        mettreChap(jeu, cid)
        val nouv = leconId(jeu)
        jeu.etape = if (nouv != null) prendrePas(jeu, nouv) else 0
        h.remove("annonce")
        jeu.indiceLecon = null
        val msg = t("hist.aile.choisie", "chapitre" to nomChapitre(cid))
        if (dit) jeu.dire(msg, 8)
        return msg
    }

    private fun prendrePas(jeu: Jeu, lid: String): Int {
        val pas = h(jeu).getJSONObject("pas")
        val s = pas.optInt(lid, 0)
        pas.remove(lid)
        return s
    }

    /** « grenier », « 3 », « Le grenier… » → l'identifiant du chapitre (ou null). Les anciennes branches aussi. */
    fun chercherChapitre(nom: String?): String? {
        val n = (nom ?: "").trim().lowercase()
        if (n.isEmpty()) return null
        // Une aile peut en nommer une autre dans son titre traduit (petite forge).
        if (n in PAR_CHAP) return n
        ANCIENNES[Bestiaire.simple(n)]?.let { return it }
        for (c in CHAPITRES) {
            if (n == c.id || n == c.piece || n == c.n.toString() || (n.length >= 3 && n in nomChapitre(c.id).lowercase())) return c.id
        }
        return null
    }

    /** les branches de l'arbre d'avant (arbre scripts…) → leur chapitre */
    private val ANCIENNES = mapOf("telephone" to "telephone", "systeme" to "machines", "tuyaux" to "bibliotheque",
        "scripts" to "atelier", "createur" to "atelier")

    /** Entrer dans une aile pas encore réveillée la choisit (s'il n'y a pas de chapitre en cours). */
    private fun visiteAile(jeu: Jeu, cwds: List<String?>) {
        if (!fini(jeu, "nid")) return
        val h = h(jeu)
        for (cwd in cwds) {
            val p = Maison.rel(jeu, cwd) ?: continue
            val c = chapitreDePiece(p.split("/")[0]) ?: continue
            if (fini(jeu, c.id) || !ouvert(jeu, c.id) || chap(jeu) == c.id) continue
            if (chapitreCourant(jeu) == null) choisir(jeu, c.id)
            else if (c.id !in liste(h, "suggere")) {
                ajouter(h, "suggere", c.id)
                jeu.dire(t(cle("hist.aile.autre"), "chapitre" to nomChapitre(c.id), "id" to c.id), 10)
            }
        }
    }

    // ---------------------------------------------------------------- avancer
    private fun finirChapitre(jeu: Jeu, c: Chapitre) {
        val h = h(jeu)
        ajouter(h, "ailes", c.id)
        jeu.log(t("hist.chapitre.fini.log", "chapitre" to nomChapitre(c.id)))
        jeu.dire(dire(jeu, "hist.${c.id}.fin"), 16)
        jeu.animer("victoire")
        jeu.ajouterXp(30)
        Quetes.recompenser(jeu, objet = c.objet, titre = c.titre, souvenir = listOf("chap", c.id))
        mettreChap(jeu, null)
        annoncerMonde(jeu)                             // un monde du Carrefour qui vient de s'ouvrir
        when {
            c.id == "reveil" -> mettreChap(jeu, "nid")
            c.id == "nid" -> jeu.dire(dire(jeu, "hist.libre.dit"), 16)
            c.id == "coeur" -> jeu.dire(dire(jeu, "hist.fin.dit"), 16)
            c.id in AILES -> if (nbAiles(jeu) == AILES_POUR_LE_COEUR) {
                jeu.log(t("hist.coeur.ouvert.log"))
                jeu.dire(dire(jeu, "hist.coeur.ouvert.dit"), 16)
            } else jeu.dire(t(cle("hist.aile.suite"), "n" to nbAiles(jeu)), 12)
        }
        h.remove("annonce")
    }

    /** Une étape réussie. Renvoie true s'il reste des étapes dans la leçon. */
    /** G-13 : le test « je connais déjà » réussi : les leçons du chapitre sont comptées faites, le chapitre se termine. */
    fun validerChapitre(jeu: Jeu, cid: String) {
        val c = PAR_CHAP[cid] ?: return
        val h = h(jeu)
        for (lid in c.lecons) ajouter(h, "faits", lid)
        jeu.etape = 0
        jeu.ajouterXp(XP_LECON_SURE * c.lecons.size)
        finirChapitre(jeu, c)
    }

    /** le moment où la dernière étape a été réussie (P2-3 : les monstres et les nouveautés attendent ce moment) */
    var dernierPas = 0L

    /** Une étape est montrée et l'enfant y travaille : monstre, défi éclair, écran « Nouveau » attendent (P2-3, P2-6). */
    fun enPleineEtape(jeu: Jeu): Boolean {
        val c = try { leconCourante(jeu) } catch (e: Exception) { null } ?: return false
        if (jeu.niveau < c.niveau) return false
        return System.currentTimeMillis() - dernierPas > 2000
    }

    private fun avancer(jeu: Jeu, les: Courante): Boolean {
        dernierPas = System.currentTimeMillis()
        val e = les.etapes[jeu.etape]
        jeu.log("✔ ${e.cmd}")
        jeu.dire(e.bravo, 12)
        Explique.apresReussite(jeu, e.cmd)          // -r, >>, 444… : expliqués une fois (Explique.kt)
        e.exploit?.let { x -> Recompenses.exploit(jeu, x)?.let { jeu.log(it); jeu.dire(it, 16) } }   // un exploit d'un monde (§ 7.6)
        jeu.etape++
        jeu.animer("content")
        if (jeu.etape < les.etapes.size) {
            Satiete.gagnerXp(jeu, 5, lecon = true)          // +20 % si elle est rassasiée (jamais moins : leçon)
            return true
        }
        finirLecon(jeu, les)
        return false
    }

    private val STAT = mapOf("tour" to "Agilité", "atelier" to "Intelligence", "dortoir" to "Force", "machines" to "Force",
        "cave" to "Force", "bibliotheque" to "Endurance", "telephone" to "Agilité")

    private fun finirLecon(jeu: Jeu, les: Courante) {
        val h = h(jeu)
        jeu.etape = 0
        ajouter(h, "faits", les.id)
        val sk = les.skill
        if (sk != null && sk !in jeu.skills) jeu.skills.add(sk)
        val c = les.chap
        if (sk != null) {
            jeu.log(t("lec.finie.log", "titre" to les.titre, "skill" to Regles.nomSkill(sk)))
            jeu.dire(t("lec.finie.dit", "skill" to Regles.nomSkill(sk)), 14)
        } else {
            jeu.log(t("hist.lecon.finie.log", "titre" to les.titre))
            jeu.dire(t("hist.lecon.finie.dit"), 12)
        }
        Forge.leconFinie(jeu, les.id)                       // la Forge : un palier fini sans aucun indice
        STAT[c.id]?.let { jeu.stats[it] = (jeu.stats[it] ?: 0) + 5 }
        Satiete.gagnerXp(jeu, 20, lecon = true)
        h.remove("annonce")
        val f = faits(jeu)
        if (c.lecons.all { it in f }) finirChapitre(jeu, c)
        else {
            jeu.etape = leconId(jeu)?.let { prendrePas(jeu, it) } ?: 0
            if (les.id in Ondes.leconsQuiOuvrent() || les.id in Sommet.leconsQuiOuvrent()) annoncerMonde(jeu)   // la Tour des Ondes (P7, M2), le Sommet (palier 3)
        }
    }

    /** Un lieu du Terminaworld hors de la zone d'aventure (« / », « /home/explorateur ») : le chemin virtuel exact. */
    private fun absOk(jeu: Jeu, cwd: String?, lieu: String) = cwd != null && Racine.virtuel(jeu.home, cwd) == lieu

    private fun ouOk(jeu: Jeu, e: Etape, cwd: String?): Boolean = when {
        e.ou == null -> true
        e.ou.startsWith("/") -> absOk(jeu, cwd, e.ou)
        else -> Maison.dans(jeu, cwd, e.ou)
    }

    private fun iciOk(jeu: Jeu, e: Etape, cwd: String?): Boolean {
        val ici = e.ici ?: return false
        if (cwd == null) return false
        if (ici.startsWith("/")) return absOk(jeu, cwd, ici)
        return if (e.exact) Maison.rel(jeu, cwd) == ici else Maison.dans(jeu, cwd, ici)
    }

    private fun tickLecon(jeu: Jeu, tapees: List<Pair<String, String?>>, morcs: List<Verif.Morceau> = emptyList()) {
        // filet de sécurité : un chapitre dont toutes les leçons sont faites se termine (le suivant démarre)
        chapitreCourant(jeu)?.let { c -> if (c.lecons.all { it in faits(jeu) }) finirChapitre(jeu, c) }
        val les = leconCourante(jeu) ?: return
        if (jeu.niveau < les.niveau) return
        val h = h(jeu)
        if (h.optString("annonce") != les.id) {
            h.put("annonce", les.id)
            if (les.chap.id !in liste(h, "ouverts")) {
                ajouter(h, "ouverts", les.chap.id)
                jeu.log(t(if (les.chap.monde) "hist.monde.log" else "hist.chapitre.log", "n" to les.chap.n, "chapitre" to nomChapitre(les.chap.id)))
                jeu.dire(dire(jeu, "hist.${les.chap.id}.debut"), 18)
            } else jeu.dire(t("lec.annonce"), 10)
            jeu.animer("parle")
        }
        if (Placement.actif(jeu)) { Placement.tick(jeu, morcs); return }   // G-13 : le test « je connais déjà » d'abord
        val avant = les.id to jeu.etape
        for (m in morcs) {
            val e = les.etapes[jeu.etape]
            val ok = Verif.motifOk(jeu, e, m.texte, m.avant) && Verif.resultatOk(jeu, e, m) && ouOk(jeu, e, m.avant.path)
            if (ok || (iciOk(jeu, e, m.apres.path) && (m.code == null || m.code == 0))) {
                if (!avancer(jeu, les)) { jeu.indiceLecon = null; return }
            }
        }
        // les étapes déjà faites (fichiers, dossier courant) passent toutes, jusqu'à la fin de la leçon s'il le faut
        for (k in les.etapes.indices) {
            val e = les.etapes[jeu.etape]
            if (e.fs?.invoke(jeu) != true && !iciOk(jeu, e, Maison.ici(jeu))) break
            if (!avancer(jeu, les)) { jeu.indiceLecon = null; return }
        }
        if (avant != (les.id to jeu.etape)) jeu.indiceLecon = null
        else if (tapees.isNotEmpty()) {
            val conseil = Placement.masquer(jeu, les.etapes[jeu.etape], indice(jeu, les.etapes[jeu.etape], tapees, morcs))
            Placement.rateUneFois(jeu, les.etapes[jeu.etape])     // mode sans aide : 3 essais ratés montrent la commande
            if (conseil != null && conseil != jeu.indiceLecon) {
                jeu.indiceLecon = conseil
                jeu.dire("💡 $conseil", 12)
            }
        }
    }

    /** Un indice quand c'est presque ça (mauvais endroit, faute de frappe, mauvais nombre…). */
    /** `aide` quand on est coincé (P2-7) : la leçon en cours, où la taper, la commande exacte (avec le cd), pourquoi. */
    fun aideLecon(jeu: Jeu): String {
        val out = mutableListOf(t("aide.lecon.titre"))
        val c = leconCourante(jeu)
        if (c == null || jeu.niveau < c.niveau) out.add(t("aide.lecon.aucune"))
        else {
            val e = c.etapes[jeu.etape]
            out.add(t("aide.lecon.etape", "titre" to c.titre, "n" to jeu.etape + 1, "total" to c.etapes.size))
            out.add(t("aide.lecon.pourquoi", "dit" to e.dit))
            val ici = Maison.ici(jeu)
            val r = ici?.let { Maison.rel(jeu, it) }
            val la = if (r != null) nomLieu(r) else ici?.let { Racine.virtuel(jeu.home, it) } ?: "?"
            val lieu = Verif.lieuAttendu(jeu, e)
            out.add(if (lieu != null && !Verif.auBonEndroit(jeu, e, ici)) t("aide.lecon.ou", "ici" to la, "lieu" to nomLieu(lieu))
                else t("aide.lecon.ok_ici", "ici" to la))
            Placement.montrer(jeu, e)                                   // mode sans aide : `aide` montre la commande
            out.add(t("aide.lecon.tape", "cmd" to Verif.commandeMontree(jeu, e, ici)))
            jeu.indiceLecon?.let { out.add("💡 $it") }
        }
        out.add(t("aide.lecon.tout.tel"))
        return out.joinToString("\n")
    }

    /** Le nom d'un lieu de la zone d'aventure pour un enfant (« » = le carrefour). */
    fun nomLieu(rel: String) = Maison.nomPiece(if (rel.isEmpty()) "grande_salle" else rel.substringBefore('/'))

    /** La commande de l'étape a été tapée mais n'a pas marché : POURQUOI (majuscules, nom mal écrit, mauvais lieu). */
    private fun indiceResultat(jeu: Jeu, e: Etape, morcs: List<Verif.Morceau>): String? {
        for (m in morcs) {
            val meme = e.re == null && Verif.premier(m.texte) == Verif.premier(e.cmd)        // étape « fichier »
            if (!meme && !Verif.motifOk(jeu, e, m.texte, m.avant)) {
                val bas = Verif.premier(m.texte)
                if (bas.isNotEmpty() && bas != bas.lowercase() && Verif.motifOk(jeu, e, m.texte.replaceFirst(bas, bas.lowercase()), m.avant))
                    return t("lec.indice.minuscules", "cmd" to e.cmd, "tape" to bas)
                continue
            }
            if (!meme && Verif.resultatOk(jeu, e, m) && ouOk(jeu, e, m.avant.path)) continue
            val manque = Verif.cheminsManquants(jeu, m.texte, m.avant)
            if (manque.isNotEmpty()) {
                val p = manque[0]
                Verif.nomProche(jeu, p, m.avant)?.let { (proche, casse) ->
                    return t(if (casse) "lec.indice.casse" else "lec.indice.nom", "tape" to p, "proche" to proche)
                }
                val lieu = Verif.lieuAttendu(jeu, e)
                if (lieu != null && Maison.rel(jeu, m.avant.path) != lieu)
                    return t("lec.indice.lieu", "lieu" to nomLieu(lieu), "cmd" to Verif.cdVers(jeu, lieu), "etape" to e.cmd)
                return t("lec.indice.manque", "nom" to p)
            }
            if (m.code == 1 && !meme) grepRien(m.texte)?.let { return it }
            if (m.code != null && m.code != 0 && !meme && !e.echoue && !e.toutCode) return t("lec.indice.rate", "cmd" to e.cmd)
        }
        return null
    }

    /** C3 : grep n'a trouvé aucune ligne (code 1) : le dire, et comment regarder le fichier (au lieu de « une erreur »). */
    fun grepRien(texte: String): String? {
        val parts = Verif.couper(texte, listOf("|")).map { it.first }
        val k = parts.indexOfFirst { Verif.premier(it) == "grep" }
        if (k < 0) return null
        if (Verif.mots(parts[k]).any { it.first.startsWith("-") && it.first.any { c -> c == 'r' || c == 'R' } }) return null
        val args = Verif.mots(parts[k]).drop(1).map { it.first }.filter { !it.startsWith("-") }
        val mot = args.firstOrNull() ?: return null
        val fichier = args.getOrNull(1) ?: if (k > 0) Verif.mots(parts[k - 1]).drop(1).map { it.first }
            .firstOrNull { !it.startsWith("-") } else null
        return if (fichier != null && fichier != "." && fichier != ".." && !fichier.endsWith("/")) t("lec.indice.grep_rien", "mot" to mot, "cmd" to "cat $fichier") else null
    }

    /** Une étape « va à … » : `cd -`, un lieu qui n'est pas là où l'enfant est, une faute. */
    private fun indiceCd(jeu: Jeu, e: Etape, morcs: List<Verif.Morceau>): String? {
        for (m in morcs) {
            val g = Regex("^(cd|pushd)\\s+(.+)$").find(m.texte.trim()) ?: continue
            val arg = g.groupValues[2].trim().trim('\'', '"')
            if (arg == "-") return if (e.ici != null) null else t("lec.indice.cd_moins", "cmd" to e.cmd)
            if (e.ici == null) continue
            if (e.depuis != null && Maison.rel(jeu, m.apres.path) != e.ici && !Verif.auBonEndroit(jeu, e, m.avant.path))
                // C1 : `cd ..` tapé ailleurs (le camp, la Racine) ne mène pas au carrefour : partir du bon lieu
                return t("lec.indice.lieu", "lieu" to nomLieu(e.depuis), "cmd" to Verif.cdVers(jeu, e.depuis), "etape" to e.cmd)
            val f = Verif.fichier(jeu, arg, m.avant)
            if (m.code != 0 && m.code != null && f != null && !f.isDirectory) {
                Verif.nomProche(jeu, arg, m.avant)?.let { (proche, casse) ->
                    return t(if (casse) "lec.indice.casse" else "lec.indice.nom", "tape" to arg, "proche" to proche)
                }
                val cmd = if (e.cmd.startsWith("cd ~") || e.cmd.startsWith("cd /") || e.ici.startsWith("/")) e.cmd else Verif.cdVers(jeu, e.ici)
                return t("lec.indice.cd_pas_ici", "nom" to arg, "cmd" to cmd)
            }
        }
        return null
    }

    /** Une commande juste mais différente de celle de l'étape : la féliciter, et dire ce que l'étape voulait. */
    private fun indiceVariante(jeu: Jeu, e: Etape, morcs: List<Verif.Morceau>): String? {
        val cles = Verif.mots(e.cmd).drop(1).map { it.first }.filter { !it.startsWith("-") && it.length >= 3 }
            .map { it.trimEnd('/').substringAfterLast('/').substringBeforeLast('.').trim('*').lowercase() }.filter { it.length >= 3 }
        for (m in morcs) {
            if (m.code != 0 || Verif.motifOk(jeu, e, m.texte, m.avant)) continue
            if (Verif.premier(m.texte) == "cd" && Verif.premier(e.cmd) != "cd") continue   // un cd n'est pas une « variante »
            if (Verif.premier(m.texte).lowercase() == Verif.premier(e.cmd).lowercase() || cles.any { it in m.texte.lowercase() })
                return t("lec.indice.variante", "cmd" to e.cmd)
        }
        return null
    }

    fun indice(jeu: Jeu, e: Etape, tapees: List<Pair<String, String?>>, morcs: List<Verif.Morceau> = emptyList()): String? {
        if (e.bravoCle == "hist.coeur2.2.bravo" && DocumentsJeu.sorties(jeu).containsKey("coeur/reponse.txt")) return t("hist.indice.nombre")
        if (e.ou != null && e.ou.startsWith("/") && e.re != null) {
            for ((l, cwd) in tapees) if (e.re.containsMatchIn(l) && !ouOk(jeu, e, cwd)) return t("hist.indice.racine", "cmd" to "cd /")
        }
        // v3 (C5) : une étape « fichier » (edite carte.txt) tapée hors de son lieu : le même indice « pas au bon endroit »
        if (e.ou != null && !e.ou.startsWith("/")) {
            for ((l, cwd) in tapees) if ((e.re?.containsMatchIn(l) ?: (Verif.premier(l).lowercase() == Verif.premier(e.cmd).lowercase()))
                && !Maison.dans(jeu, cwd, e.ou)) {
                return t("hist.indice.piece", "piece" to Maison.nomPiece(if (e.ou.isNotEmpty()) e.ou else "grande_salle"),
                    "cmd" to "cd ~/${jeu.terrain.name}/${e.ou}".trimEnd('/'))
            }
        }
        if (e.ici != null) return indiceCd(jeu, e, morcs)
        val lignes = tapees.map { it.first }
        Port.indice(jeu, e, tapees)?.let { return it }            // le Port : un trou « … » recopié, un messager perdu
        Citadelle.indice(jeu, e, tapees)?.let { return it }       // la Citadelle : un trou « ? », un sudo, un drapeau faux
        Crypte.indice(jeu, e, tapees)?.let { return it }          // la Crypte : gpg sans --homedir, une mauvaise roue…
        Machines.indice(jeu, e, tapees)?.let { return it }        // la Salle des Rouages : un sudo, une mauvaise réponse…
        Ondes.indice(jeu, e, tapees)?.let { return it }           // la Tour des Ondes : un « ? » recopié, la cible isolée…
        Guilde.indice(jeu, e, tapees)?.let { return it }          // la Guilde : /dev, un sudo, une mauvaise réponse…
        Observatoire.indice(jeu, e, tapees)?.let { return it }    // l'Observatoire : sudo, rm -rf, une consigne floue…
        Temps.indice(jeu, e, tapees)?.let { return it }           // la Bibliothèque du Temps : --global, la photo apparue, HEAD détachée…
        Donnees.indice(jeu, e, tapees)?.let { return it }         // la Salle des Données : pas de tableau, -F, oublié, sed sans g…
        Forge.indice(jeu, e, tapees)?.let { return it }           // la Forge : guillemets autour de #!, > au lieu de >>, un prénom…
        Atelier.indice(jeu, e, tapees)?.let { return it }         // l'Atelier : un vrai matériel, la LED, le moteur, la boucle…
        Sommet.indice(jeu, e, tapees)?.let { return it }          // le Sommet : sudo, un « ? », ./script.sh, xargs sans -0…
        Controle.indice(jeu, e, tapees)?.let { return it }        // le Poste de Contrôle : sudo, le veilleur, un cron sans guillemets…
        indiceCd(jeu, e, morcs)?.let { return it }
        indiceRm(jeu, e, tapees)?.let { return it }
        indiceResultat(jeu, e, morcs)?.let { return it }
        if (Indices.fauteDeFrappe(lignes, e.cmd, chiffres = true) == null) indiceChemin(jeu, e, tapees)?.let { return it }
        return Indices.lecon(jeu, e, lignes) ?: indiceVariante(jeu, e, morcs)
    }

    private val RECURSIF = Regex("^-\\w*[rR]")

    /** Le dossier visé par un mot tapé (relatif au dossier courant, ou ~/…). */
    private fun cible(jeu: Jeu, cwd: String?, mot: String): File = when {
        mot.startsWith("~/") -> File(jeu.home, mot.substring(2))
        mot.startsWith("/") -> File(mot)
        else -> File(cwd ?: jeu.home.path, mot)
    }

    /** rm sur une pièce (« rm debarras » échoue) ; rmdir sur une pièce pleine (« rmdir vieille_cabane » refuse). */
    private fun indiceRm(jeu: Jeu, e: Etape, tapees: List<Pair<String, String?>>): String? {
        for ((l, cwd) in tapees) {
            val mots = l.trim().split(Regex("\\s+"))
            val cmd = mots[0].lowercase()
            val args = mots.drop(1).filter { !it.startsWith("-") }
            if (cmd == "rm" && mots.drop(1).none { RECURSIF.containsMatchIn(it) }) {
                args.firstOrNull { cible(jeu, cwd, it).isDirectory }?.let { return t("hist.indice.rmdir", "nom" to it.trimEnd('/')) }
            }
            if (cmd == "rmdir" && e.cmd.startsWith("rm -r")) {
                args.firstOrNull { cible(jeu, cwd, it).list()?.isNotEmpty() == true }
                    ?.let { return t("hist.indice.plein", "nom" to it.trimEnd('/'), "cmd" to e.cmd) }
            }
        }
        return null
    }

    /**
     * Le fichier de l'étape n'est pas arrivé au bon endroit DANS le terrain (sinon Indices.lecon dit d'y aller) :
     * c'est devenu un dossier (mkdir nid/lit.txt), ou la commande a été tapée sans son chemin (touch lit.txt dans la
     * grande salle), ou depuis une autre pièce (touch nid/lit.txt dans le nid).
     */
    private fun indiceChemin(jeu: Jeu, e: Etape, tapees: List<Pair<String, String?>>): String? {
        val rel = e.cree ?: return null
        if ('/' !in rel || rel !in e.cmd || e.fs?.invoke(jeu) == true) return null
        val f = File(jeu.terrain, rel)
        if (f.isDirectory) return t("hist.indice.dossier", "nom" to f.name, "rel" to rel, "cmd" to e.cmd)
        val premier = e.cmd.split(" ")[0].lowercase()
        for ((l, cwd) in tapees) {
            if (l.trim().split(Regex("\\s+"))[0].lowercase() != premier) continue
            val r = Maison.rel(jeu, cwd) ?: continue
            return if (r.isEmpty()) t("hist.indice.chemin", "cmd" to e.cmd)
            else t("hist.indice.depuis", "terrain" to "cd ~/${jeu.terrain.name}", "cmd" to e.cmd)
        }
        return null
    }

    // ---------------------------------------------------------------- attirance du chapitre
    /** La famille du chapitre en cours, si sa commande a déjà été goûtée (sinon le serveur refuserait). */
    fun familleAttiree(jeu: Jeu): String? {
        val fam = chapitreCourant(jeu)?.famille ?: return null
        return if (Bestiaire.familles()[fam] in jeu.vus) fam else null
    }

    // ---------------------------------------------------------------- le carnet d'aventure
    /** Chaque nouvelle commande goûtée est rangée avec le moment de l'histoire où on l'a apprise. */
    fun noter(jeu: Jeu) {
        val carnet = h(jeu).getJSONObject("carnet")
        val c = chapitreCourant(jeu)
        val ou = c?.id ?: if (fini(jeu, "nid")) "libre" else "reveil"
        for (cmd in jeu.vus) if (!carnet.has(cmd)) carnet.put(cmd, ou)
    }

    /** Le moment de l'histoire où la commande a été apprise (carnet d'aventure), ou « ». */
    fun quand(jeu: Jeu, mot: String): String {
        val ou = jeu.extra.optJSONObject("histoire")?.optJSONObject("carnet")?.optString(mot)?.ifEmpty { null } ?: return ""
        if (ou == "avant" || ou == "libre") return t("hist.carnet.$ou")
        return t(cle("hist.$ou.court"))
    }

    /** Les souvenirs du carnet : chapitres réveillés, quêtes finies, titres, objets. */
    fun souvenirs(jeu: Jeu): List<String> {
        val q = Quetes.q(jeu)
        val out = mutableListOf("", t("lex.souvenirs"))
        val a = ailes(jeu)
        for (cid in a) out.add("  ✓ " + nomChapitre(cid))
        if (a.isEmpty()) out.add("  " + t("lex.souvenirs.aucun"))
        out.add("  " + t("lex.souvenirs.quetes", "n" to Quetes.liste(q, "finies").size))
        val titres = Quetes.liste(q, "titres")
        if (titres.isNotEmpty()) out.add("  " + t("lex.souvenirs.titres", "liste" to titres.joinToString(", ") { t("qu.titre.$it") }))
        val objets = Quetes.liste(q, "objets")
        if (objets.isNotEmpty()) out.add("  " + t("lex.souvenirs.objets", "liste" to objets.takeLast(12).joinToString(", ") { t("qu.objet.$it") }))
        return out
    }

    // ---------------------------------------------------------------- migration des anciennes sauvegardes
    /** les leçons d'avant que d'autres leçons de l'histoire remplacent */
    private val COUVRE = mapOf("systeme0" to listOf("cave0", "dortoir0"))
    private val BRANCHES = listOf("telephone", "systeme", "tuyaux", "scripts", "createur")

    /** Range la progression d'avant (tronc commun + arbre du téléphone) dans les chapitres, sans rien perdre. */
    fun migrer(jeu: Jeu) {
        val ancien = jeu.extra.optJSONObject("histoire")
        if (ancien != null && ancien.has("v")) return
        val L = jeu.lecon
        val s = jeu.etape
        val faits = mutableListOf<String>()
        val pas = JSONObject()
        fun fait(vararg ids: String) { for (x in ids) if (x !in faits) faits.add(x) }
        if (L >= 1) fait("t0")
        if (L >= 2) fait("reveil1", "nid0", "debarras")
        if (L >= 3) fait("nid1")
        if (L >= 4) fait("t3")
        if (L >= 5) fait("t4")
        var courant: String? = null
        when (L) {
            0 -> pas.put("t0", s)
            2 -> if (s <= 1) pas.put("nid1", s) else { fait("nid1"); pas.put("biblio1", 0) }   // le grep est la 1re étape de biblio1
            3 -> { pas.put("t3", s); courant = "cave" }
            4 -> { pas.put("t4", s); courant = "grenier" }
        }
        val arbre = jeu.extra.optJSONObject("arbre")
        val progres = arbre?.optJSONObject("progres")
        for (b in BRANCHES) {
            val n = progres?.optInt(b) ?: 0
            for (i in 0 until n) { val lid = "$b$i"; fait(*(COUVRE[lid] ?: listOf(lid)).toTypedArray()) }
        }
        val b = arbre?.optString("active")?.ifEmpty { null }
        if (b != null && b in BRANCHES && L >= 5) {
            val lid = "$b${progres?.optInt(b) ?: 0}"
            if (lid == "systeme0") {                              // whoami, id → la cave ; ps → le dortoir
                if (s >= 2) { fait("cave0"); pas.put("dortoir0", 1); courant = "dortoir" }
                else { if (s > 0) pas.put("cave0", s + 1); courant = "cave" }
            } else if (jeu.catalogue.containsKey(lid)) {
                if (s > 0) pas.put(lid, s)
                courant = chapitreDeLecon(lid)?.id ?: courant
            }
        }
        if ("nid1" in faits) fait("secrets")       // le tronc commun fini : l'exploration était déjà ouverte (v3)
        if ("reveil1" in faits) fait("racine")     // le chapitre 1 était fini (v4)
        if ("t3" in faits && "cave0" in faits) fait("gardien")
        val h = JSONObject().put("v", 2).put("chap", "reveil").put("faits", JSONArray(faits)).put("ailes", JSONArray())
            .put("pas", pas).put("ouverts", JSONArray()).put("carnet", JSONObject()).put("meubles", JSONArray())
            .put("suggere", JSONArray()).put("born", System.currentTimeMillis() / 1000)
        jeu.extra.put("histoire", h)
        val a = CHAPITRES.filter { c -> c.lecons.all { it in faits } }.map { it.id }
        h.put("ailes", JSONArray(a))
        mettreChap(jeu, when {
            !fini(jeu, "reveil") -> "reveil"
            !fini(jeu, "nid") -> "nid"
            courant != null && !fini(jeu, courant) -> courant
            else -> null
        })
        h.put("ouverts", JSONArray(a))
        jeu.etape = leconId(jeu)?.let { prendrePas(jeu, it) } ?: 0
        if (L >= 2 && !jeu.extra.has("maison")) jeu.extra.put("maison", JSONObject().put("visites", JSONArray(listOf("", "nid"))))
        val carnet = h.getJSONObject("carnet")
        for (cmd in jeu.vus) carnet.put(cmd, "avant")
    }

    // ---------------------------------------------------------------- à chaque tour de jeu
    /** Après une commande tapée (ligne), ou de temps en temps (ligne = null) ; cwd : le dossier courant du terminal. */
    /** Annonce UN monde du Carrefour qui vient de s'ouvrir ; s'il y en a d'autres (le Port et la Crypte s'ouvrent
     *  ensemble), le suivant attend le tour d'après : une nouvelle à la fois (comme histoire.annoncer_monde sur PC). */
    fun annoncerMonde(jeu: Jeu): Boolean {
        val h = h(jeu)
        if (Port.annonce(jeu) || Citadelle.annonce(jeu) || Crypte.annonce(jeu) || Machines.annonce(jeu) || Ondes.annonce(jeu) || Guilde.annonce(jeu) ||
            Observatoire.annonce(jeu) || Donnees.annonce(jeu) || Forge.annonce(jeu) ||
            Atelier.annonce(jeu) || Controle.annonce(jeu) || Sommet.annonce(jeu) || Temps.annonce(jeu)) { h.put("annonce_attente", true); return true }
        h.remove("annonce_attente")
        return false
    }

    fun tick(jeu: Jeu, ligne: String?, colle: Boolean, cwd: File? = null, code: Int? = null) {
        val hh = h(jeu)
        if (hh.optBoolean("annonce_attente")) annoncerMonde(jeu)
        val depart = Maison.ici(jeu)?.let { File(it) } ?: cwd ?: jeu.home
        val tapees = Maison.suivre(jeu, ligne, colle, cwd)
        Machines.surveiller(jeu, ligne)                // les pièces interrogées s'allument (l'ordinateur ouvert)
        Forge.surveiller(jeu, ligne)                   // la Forge : la recette de la cabane marche du premier coup ?
        Atelier.surveiller(jeu, ligne)                 // l'Atelier : un vrai matériel ou sudo → « avec un adulte » (une fois)
        meubler(jeu)
        visiteAile(jeu, tapees.map { it.second } + Maison.ici(jeu))
        // G-34 : chaque morceau de la ligne (`cd / && ls`) est jugé sur son résultat (code de sortie du shell)
        val morcs = tapees.flatMap { (l, _) -> Verif.morceaux(jeu, l, depart, cwd ?: depart, code) }
        tickLecon(jeu, morcs.map { it.texte to it.avant.path }, morcs)
        meubler(jeu)
        Quetes.tick(jeu, tapees)
        Reveil.tick(jeu)                               // 3 nov. : le Terminaworld se réveille, biome par biome
        noter(jeu)
    }

    // ---------------------------------------------------------------- écrans
    /** Le menu des chapitres (aile, arbre). */
    fun lignesAiles(jeu: Jeu): List<String> {
        val out = mutableListOf("── 🏚 " + t("hist.menu.titre") + " ──", "")
        val f = faits(jeu)
        for (c in CHAPITRES) {
            val etat = when {
                fini(jeu, c.id) -> "✓ " + t("hist.menu.reveillee")
                chap(jeu) == c.id -> "▶ " + t("hist.menu.en_cours")
                ouvert(jeu, c.id) -> t("hist.menu.libre")
                c.id == "coeur" -> t("hist.coeur.ferme", "n" to nbAiles(jeu), "total" to AILES_POUR_LE_COEUR)
                c.monde -> t("port.ferme.court", "manque" to mondeManque(jeu, c.id).joinToString(", "))
                else -> t("hist.menu.fermee")
            }
            val num = if (c.n > 0) "%2d".format(c.n) else " +"
            out.add("$num. ${Maison.ICONES[c.piece] ?: ""} ${nomChapitre(c.id)} (${c.lecons.count { it in f }}/${c.lecons.size} · ${c.piece}/)  $etat")
        }
        out.add("")
        out.add(t(cle("hist.menu.aide")))
        out.add(t("app.arbre.competences", "liste" to (if (jeu.skills.isEmpty()) t("app.arbre.aucune") else jeu.skills.joinToString(", ") { Regles.nomSkill(it) })))
        return out
    }

    /** Ce que l'écran principal montre quand il n'y a pas de leçon : (titre, texte) ou null. */
    fun bandeau(jeu: Jeu): Pair<String, String>? {
        if (chapitreCourant(jeu) != null) return null
        if (fini(jeu, "coeur")) return t("hist.fin.titre") to t(cle("hist.fin.suite"))
        if (fini(jeu, "nid")) return t("hist.choisir.titre") to t(cle("hist.choisir.aide"), "n" to nbAiles(jeu))
        return null
    }
}

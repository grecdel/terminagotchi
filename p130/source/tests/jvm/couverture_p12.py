"""P1.2, JDK 17. Reprendre les options d’inventaire_enfant.py sans --revision.
Ajouter --parcours journal-du-parcours-P1 et --langues dossier-des-JSON-de-9c5d019.
--sortie est le préfixe des deux rapports. Aucun modèle n'est exécuté.
"""
import argparse
import ast
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

REVISION = '9c5d019'
BASE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
for champ in ('classes', 'android', 'stdlib', 'json', 'assets', 'langues', 'parcours', 'sortie'):
    parser.add_argument('--' + champ, type=Path, required=True)
args = parser.parse_args()


def verifier(ok, msg):
    if not ok:
        raise ValueError(msg)


def empreinte(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def constante(fichier, nom):
    # Ne jamais importer ni exécuter le scénario qui tape les commandes.
    arbre = ast.parse((BASE / fichier).read_text())
    valeur, = [ast.literal_eval(n.value) for n in ast.walk(arbre) if isinstance(n, ast.Assign)
               and any(isinstance(k, ast.Name) and k.id == nom for k in n.targets)]
    return valeur


verifier(empreinte(args.json) == "3cf6cd6892e32e2b4c1c39e0f52f5248a2f5b37646fdfbb79a66b46b618414ed",
         "org.json 20240303 attendu")
journal = args.parcours.read_text()
traces = [s.split(", ") for s in re.findall(r"^OK parcours : (.+)$", journal, re.M)]
verifier(len(traces) == 2 and traces[0] == traces[1] and len(set(traces[0])) == 22,
         "Deux parcours P1 identiques de 22 leçons requis")
acquis = traces[0]
mocks = constante("parcours_enfant.py", "mocks")
source = constante("inventaire_enfant.py", "source")
ref = (BASE / "SanteSauvegarde.kt").read_text()
appareil = ref[ref.index("class ActifsSS"):ref.index("var okSS")]
# Réutiliser l'inventaire Kotlin et ses contrôles. Compléter son JSON en mémoire.
point = '    check(lecons.length() == catalogue.size && appels.get() == 0)'
verifier(source.count(point) == 1, "Structure de l'inventaire modifiée")
extra = r"""
    val en = listOf("fr", "en")
    val info = JSONObject()
    val controles = JSONObject()
    val historique = Histoire.h(jeu)
    val tous = chapitres.map { it.id }
    fun porte(cid: String, ailes: List<String>, faits: List<String>): Boolean {
        historique.put("ailes",JSONArray(ailes)).put("faits",JSONArray(faits))
        return Histoire.ouvert(jeu,cid)
    }
    val deja = File(args[1],"faits.json").readText().let { JSONArray(it) }
    val faitsBase = (0 until deja.length()).map { deja.getString(it) }
    val finis = chapitres.filter { faitsBase.containsAll(it.lecons) }.map { it.id }
    for (c in chapitres) {
        check(porte(c.id,tous,ids))
        val dep = JSONObject().put("ouvertProfilP1",porte(c.id,finis,faitsBase))
        val reqChap = tous.filter { !porte(c.id,tous-it,ids) }
        val reqLec = ids.filter { !porte(c.id,tous,ids-it) }
        dep.put("chapitres",JSONArray(reqChap)).put("lecons",JSONArray(reqLec))
        when (c.id) {
            "coeur" -> {
                val n = Histoire.AILES_POUR_LE_COEUR
                check(!porte(c.id,Histoire.AILES.take(n-1),emptyList()))
                check(porte(c.id,Histoire.AILES.take(n),emptyList()))
                dep.put("minimumAiles",n).put("ailesPossibles",JSONArray(Histoire.AILES))
            }
            "sommet" -> {
                val candidats = Sommet.leconsQuiOuvrent().filter { it in ids }.sorted()
                val n = (1..candidats.size).first { porte(c.id,emptyList(),candidats.take(it)) }
                check(!porte(c.id,emptyList(),candidats.take(n-1)))
                val mondes = candidats.map { Histoire.chapitreDeLecon(it)!!.id }
                check(mondes.distinct().size == candidats.size)
                check(porte(c.id,mondes.take(n),emptyList()))
                dep.put("minimumMondes",n).put("paliersPossibles",JSONArray(candidats))
                    .put("mondesPossibles",JSONArray(mondes))
            }
            else -> check(porte(c.id,reqChap,reqLec)) { "Porte non expliquée : ${c.id}" }
        }
        controles.put(c.id,dep)
        for ((index,id) in c.lecons.withIndex()) {
            val l = catalogue.getValue(id)
            val avant = c.lecons.take(index)
            historique.put("chap",c.id).put("ailes",JSONArray(tous-c.id))
                .put("faits",JSONArray(ids.filter { it !in c.lecons } + avant))
            check(Histoire.leconId(jeu) == id) { "Chaîne incorrecte : $id" }
            val x = JSONObject().put("anterieures",JSONArray(avant)).put("rang",index+1)
            val textes = JSONArray()
            for (code in en) {
                check(Langue.definir(code)==code)
                fun texte(num:Int,champ:String,cle:String,affiche:()->String?) {
                    val sorties = JSONArray()
                    for (p in 0..2) {
                        Histoire.palier = p
                        sorties.put(affiche() ?: "")
                    }
                    textes.put(JSONObject().put("langue",code).put("etape",num)
                        .put("champ",champ).put("cle",Histoire.cle(cle)).put("sorties",sorties))
                }
                texte(0,"titre",l.titreCle){l.titre}
                for ((i,e) in l.etapes.withIndex()) {
                    texte(i+1,"dit",e.ditCle){e.dit}
                    texte(i+1,"bravo",e.bravoCle){e.bravo}
                    e.astuceCle?.let { k -> texte(i+1,"astuce",k){e.astuce} }
                    val k = e.adulteCle ?: e.ditCle.takeIf { it.endsWith(".dit") }?.removeSuffix(".dit")?.plus(".adulte")
                    if (k != null) texte(i+1,"adulte",k){e.adulte}
                }
            }
            info.put(id,x.put("textes",textes))
        }
    }
    File(args[1],"detail.json").writeText(JSONObject().put("portes",controles)
        .put("infos",info).put("finis",JSONArray(finis)).toString())
"""
source = source.replace(point, extra + point)
verifier(not any(x in source for x in ('.executer(', '.apresCommande(', '.exec(', 'ProcessBuilder')),
         "Le banc doit rester sans exécution de commandes")
with tempfile.TemporaryDirectory() as temp:
    tmp = Path(temp)
    (tmp / 'faits.json').write_text(json.dumps(acquis))
    for classe, contenu in mocks.items():
        fichier = tmp / (classe + ".java")
        fichier.parent.mkdir(exist_ok=True, parents=True)
        fichier.write_text("package " + classe.rsplit("/", 1)[0].replace("/", ".") + ";\n" + contenu)
    ressources = tmp / "assets"
    ressources.mkdir()
    for f in args.assets.resolve().iterdir():
        if f.name != "langues":
            (ressources/f.name).symlink_to(f)
    (ressources / 'langues').symlink_to(args.langues.resolve(), target_is_directory=True)
    cp = os.pathsep.join(str(p.resolve()) for p in (tmp,args.classes,args.json,args.stdlib,args.android))
    subprocess.run(['javac','-cp',cp,'-d',tmp,*tmp.rglob('*.java')], check=True)
    kt = tmp/'Inventaire.kt'
    kt.write_text(source + '\n' + appareil)
    subprocess.run(['kotlinc','-Xskip-metadata-version-check','-jvm-target','17','-cp',cp,
                    kt,'-nowarn','-d',tmp/'tests.jar'],check=True)
    subprocess.run(['java','-Djava.io.tmpdir='+temp,'-cp',str(tmp/'tests.jar')+os.pathsep+cp,
                    'InventaireKt',ressources,tmp], cwd=tmp,check=True)
    inventaire = json.loads((tmp/'donnees.json').read_text())
    detail = json.loads((tmp/'detail.json').read_text())

verifier(re.findall(r'^Profil de test (\w+)$', journal, re.M) == ['fr', 'en'], "Profils P1 manquants")
verifier(inventaire['tentativesExternes'] == 0, "Effet externe")
dicos = {lg:json.loads((args.langues/(lg+'.json')).read_text()) for lg in ('fr','en')}
portes = detail['portes']
classes = args.classes/'fr/terminagotchi'
empreintes = {p.name:empreinte(p) for p in sorted(classes.glob('*.class'))
              if p.stem.split('$')[0] in ('Shell','Commandes','Jeu','Port','Histoire','Sommet')
              and p.stem.endswith(('$Companion','Shell','Commandes','Jeu','Port','Histoire','Sommet'))}
verifier(empreintes.get('Shell$Companion.class') == '80c58383282c939ca31a29d719eb5690e01a64a6b5312693d6b05ab908b1451e'
         and empreintes.get('Commandes$Companion.class') == '02946957aa90b7ff47da5bd63b01f9ef105a1596f0e6652b822449cfaad8b26a',
         "Filtres de référence P1 différents, vérifier la révision avant de recalculer")
verifier(set(dicos['fr']) == set(dicos['en']), "Dictionnaires de référence différents")
catalogue = [l for l in inventaire['lecons'] if l['chapitre']!='hors-chapitres']
verifier(len(catalogue)==165 and set(acquis) <= {l['id'] for l in catalogue}, "Catalogue de référence attendu")
reste = [l for l in catalogue if l['id'] not in acquis]
port = [l for l in reste if l['chapitre']=='port']
autres = [l for l in reste if l['chapitre']!='port']
verifier([l['id'] for l in port] == [f'port{i}' for i in range(6,12)] and len(autres)==137, "Partition P1.2")
anomalies = []
for l in reste:
    ident = l['id']
    info = detail['infos'][ident]
    l['rang'] = info['rang']
    l['anterieures'] = info['anterieures']
    l['attente'] = [lid for lid in l['anterieures'] if lid not in acquis]
    l['accessibleSelonPrerequis'] = portes[l['chapitre']]['ouvertProfilP1'] and not l['attente']
    l['refus'] = []
    l['titres'] = {}
    for n, e in enumerate(l['etapes'],1):
        e['numero'] = n
        e['cles'] = {}
        if e['classe']=='refusée':
            l['refus'].append(n)
    for t in info['textes']:
        lg, k, n = t['langue'], t['cle'], t['etape']
        # Le chargeur peut revenir au français. Contrôler la clé physique indépendamment.
        brut = dicos[lg].get(k)
        rendu = t['sorties']
        trous = sorted({v for s in rendu for v in re.findall(r'\{[a-zA-Z_]\w*\}',s)})
        ok = bool(isinstance(brut,str) and brut.strip() and all(s.strip() for s in rendu) and not trous)
        if not ok:
            anomalies.append(dict(lecon=ident,etape=n,langue=lg,cle=k,trous=trous))
        if n:
            l['etapes'][n-1]['cles'].setdefault(lg,{})[t['champ']] = k
        else:
            l['titres'][lg] = {'cle':k,'texte':rendu[0] if ok else None}
    for e in l['etapes']:
        verifier(all({'dit','bravo'} <= set(e['cles'][lg]) for lg in dicos), "Consigne manquante")


def bilan(ls):
    etapes = [e for l in ls for e in l['etapes']]
    comptes = Counter(e['classe'] for e in etapes)
    textes = {}
    for lg in dicos:
        refs = [t for l in ls for t in detail['infos'][l['id']]['textes'] if t['langue']==lg]
        textes[lg] = dict(cles=len({r['cle'] for r in refs}), occurrences=len(refs),
                          champs=dict(Counter(r['champ'] for r in refs)),
                          anomalies=sum(a['langue']==lg and a['lecon'] in {l['id'] for l in ls} for a in anomalies))
    return dict(lecons=len(ls), etapes=len(etapes), exercice=comptes['exercice'], locale=comptes['locale'],
                refus=comptes['refusée'], sansRefus=sum(not l['refus'] for l in ls),
                expert=sum(e['expert'] for e in etapes), echecAttendu=sum(e['echecAttendu'] for e in etapes),
                reseauFacultatif=sum(e['reseauFacultatif'] for e in etapes), textes=textes)


plan = [
    ('Port en cours', ['port'], 'Reprendre après port5, tester la reprise et les erreurs sans ouvrir de connexion.'),
    ('Deux ailes pour le Cœur', ['machines','dortoir'], 'Simuler les mesures et les processus. Les trois ailes déjà terminées passent alors à cinq.'),
    ('Cœur et chemins secondaires', ['coeur','atelier','tour','telephone'], 'Séparer les exercices du système réel. Aucun appel, message, navigateur ou interpréteur externe.'),
    ('Accès aux mondes', ['machinerie','citadelle'], 'Viser sm3 et cit3. Avec port3, ils fournissent trois paliers distincts. cit0 ouvre déjà la Crypte si le tronc est validé.'),
    ('Mondes dépendants', ['ondes','crypte'], 'Vérifier séparément les deux conditions des Ondes, puis la restauration de la progression.'),
    ('Construction et données', ['forge','robots','temps','donnees'], 'Tester les fichiers du terrain et la reprise sans écraser les créations existantes.'),
    ('Autres mondes et Sommet', ['guilde','observatoire','controle','sommet'], 'Contrôler les paliers puis chaque fin de chapitre sur une copie temporaire.')
]
verifier(Counter(c for _,chs,_ in plan for c in chs)==Counter(set(l['chapitre'] for l in reste)),
         "Le plan doit couvrir chaque chapitre restant exactement une fois")
lots = [dict(nom=nom,chapitres=chs,objectif=but,bilan=bilan([l for l in reste if l['chapitre'] in chs]))
        for nom,chs,but in plan]
totaux = {'port6–11':bilan(port),'autres':bilan(autres),'total':bilan(reste)}
donnees = dict(reference=REVISION,classes=empreintes, langues={lg:empreinte(args.langues/(lg+'.json')) for lg in dicos},
               journalSHA256=empreinte(args.parcours), validationsP1=acquis, chapitresFinisP1=detail['finis'],
               tentativesExternes=inventaire['tentativesExternes'], bilans=totaux, anomalies=anomalies,
               portes=portes, plan=lots, lecons=port+autres)
r = ['# Termina · Couverture Android restante au départ de P1.2', '',
     'Base locale `9c5d019`. Cet état précède les travaux sur port6 à port11. Les deux parcours P1 en français et en anglais indiquent les mêmes 22 leçons acquises. Les 143 autres leçons des 24 chapitres sont comptées une seule fois. Les trois anciennes entrées hors chapitres et l’œuf sont exclus.', '',
     '| Périmètre | Leçons | Étapes | Exercices | Consultations | Refus | Leçons sans refus |',
     '|---|---:|---:|---:|---:|---:|---:|']
for nom,b in totaux.items():
    r.append(f'| {nom} | {b["lecons"]} | {b["etapes"]} | {b["exercice"]} | {b["locale"]} | {b["refus"]} | {b["sansRefus"]} |')
b=totaux['total']
r.extend(['', '## Ce qui a été vérifié', '',
    f'Les classes release P1 ont fourni les modèles exacts de Jeu.catalogue. Shell.exercice et Commandes.locale ont été interrogés sans exécuter ces modèles. Les {b["expert"]} étapes expertes sont incluses, ainsi que {b["echecAttendu"]} étapes attendant un échec. Le niveau, les options, les fichiers et le traitement spécifique de l’interface peuvent changer le résultat. Une ligne acceptée ne prouve aucune réussite. Aucun appareil ni trafic réel testé.', '',
    'Les conditions viennent de Histoire.ouvert sur des états fictifs, par retrait individuel puis recomposition des prérequis. Les seuils du Cœur et du Sommet sont contrôlés juste avant et au seuil. L’ordre interne a été vérifié par Histoire.leconId. Les niveaux dépendent de la progression. Le profil P1 est reconstitué à partir des identifiants acquis, sans injection dans une partie réelle.', '',
    'La colonne « ouvert » indique uniquement la porte du chapitre sur ce profil. Les leçons antérieures du même chapitre restent nécessaires. Le JSON fournit les étapes, les modèles exacts, les lieux, les clés et les dépendances par leçon.', '',
    '## Textes français et anglais', ''])
for lg,x in b['textes'].items():
    r.append(f'- {lg.upper()} · {x["cles"]} clés distinctes, {x["occurrences"]} occurrences vérifiées à trois niveaux de vocabulaire, {x["anomalies"]} anomalie(s).')
r.extend(['','Vérification directe des deux dictionnaires sans accepter un repli français. Titres, consignes, réussites, textes adultes et astuces définies sont contrôlés. Les paramètres nommés non résolus sont signalés. Le quantificateur numérique de som3 fait partie de la leçon. Ni relecture linguistique complète ni validation du rendu.','',
          '## Tranches proposées',''])
for i,lot in enumerate(lots,1):
    r.append(f'{i}. **{lot["nom"]}** · {lot["bilan"]["lecons"]} leçons ({", ".join(lot["chapitres"])}). {lot["objectif"]}')
r.extend(['','## Détail par chapitre','',
          'Les numéros de refus commencent à 1. Le tiret indique qu’aucun modèle de cette leçon n’est refusé. Pour le Port, les modèles refusés sont également détaillés en fin de rapport.'])
for lot in lots:
    for cid in lot['chapitres']:
        g=portes[cid]
        req=', '.join(g['chapitres']+g['lecons'])
        if cid=='coeur':
            req='5 ailes sur 7 parmi '+', '.join(g['ailesPossibles'])
        if cid=='sommet':
            req='3 mondes distincts terminés ou au palier correspondant parmi '+', '.join(g['paliersPossibles'])
        r.extend(['',f'### {cid} · {"ouvert" if g["ouvertProfilP1"] else "fermé"}', '',
                  'Prérequis — '+req+'.', '', '| Leçon | Titre FR | Étapes | Refus | Numéros refusés |',
                  '|---|---|---:|---:|---|'])
        for l in reste:
            if l['chapitre']==cid:
                titre=l['titre'].replace('|','&#124;')
                r.append(f'| {l["id"]} | {titre} | {len(l["etapes"])} | {len(l["refus"])} | {", ".join(map(str,l["refus"])) or "—"} |')
r.extend(['','## Port · modèles refusés à la référence',''])
for l in port:
    r.append(f'- **{l["id"]}** · '+', '.join(chr(96)+e['commande']+chr(96) for e in l['etapes'] if e['classe']=='refusée'))
args.sortie.parent.mkdir(parents=True,exist_ok=True)
args.sortie.with_suffix('.json').write_text(json.dumps(donnees,ensure_ascii=False,indent=2)+'\n')
args.sortie.with_suffix('.md').write_text('\n'.join(r)+'\n')
print(json.dumps(totaux,ensure_ascii=False))
verifier(not anomalies, "Anomalies de traduction à vérifier dans le JSON")

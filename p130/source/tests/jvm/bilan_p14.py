"""Bilan local des filtres et parcours. Python 3.10+, bibliothèque standard.

python3 tests/jvm/bilan_p14.py [--p12 ../p12] [--p13 ../p13] [--p14 ../p14]
--test-p13 compare P1.3 à lui-même en mémoire sans écrire de rapport.
Aucun modèle lu dans les inventaires n'est exécuté.
"""
import argparse
from collections import defaultdict
import hashlib
import html
import json
from pathlib import Path

REFUS = "refusée"
FILTRES = {"exercice": "Shell.exercice", "locale": "Commandes.locale"}
RACINE = Path(__file__).resolve().parents[3]


def verifier(ok, message):
    if not ok:
        raise ValueError(message)


def lire_parcours(journal):
    profils = []
    lignes = []
    profil = None
    for ligne in journal.splitlines():
        if ligne.startswith("Profil de test "):
            profil = ligne.split()[-1]
        if ligne.startswith("OK parcours : "):
            profils.append(profil)
            lignes.append([x.strip() for x in ligne.split(" : ", 1)[1].split(",")])
            profil = None
    verifier(len(lignes) == 2 and lignes[0] == lignes[1], "Deux parcours identiques requis")
    verifier(set(profils) == {"fr", "en"}, "Profils FR et EN attendus")
    verifier(len(set(lignes[0])) == len(lignes[0]), "Leçon répétée dans le journal")
    return lignes[0], profils


def indexer(doc):
    verifier(doc["tentativesExternes"] == 0, "Tentative externe dans l’inventaire")
    ls = [l for l in doc["lecons"] if l["chapitre"] != "hors-chapitres"]
    index = {l["id"]: l for l in ls}
    verifier(len(ls) == len(index) == 165, "Catalogue de 165 identifiants uniques attendu")
    for l in ls:
        for e in l["etapes"]:
            verifier(e["classe"] in {*FILTRES, REFUS} and e["commande"].strip(),
                     "Classe ou modèle inconnu dans " + l["id"])
    return index


def regrouper(lignes):
    groupes = defaultdict(list)
    for x in lignes:
        groupes[x["commande"].split()[0]].append(x)
    resultat = []
    for nom, groupe in groupes.items():
        ids = sorted({x["id"] for x in groupe})
        modeles = sorted({x["commande"] for x in groupe})
        resultat.append(dict(commande=nom, lecons=ids, etapes=len(groupe), modeles=modeles))
    return sorted(resultat, key=lambda x: (-len(x["lecons"]), -x["etapes"], x["commande"]))


def mesures(lignes):
    return dict(lecons=len({x["id"] for x in lignes}), etapes=len(lignes),
                commandes=len(regrouper(lignes)), modeles=len({x["commande"] for x in lignes}))


def verifier_traces(journal, acquis13, nouvelles):
    # Une trace par étape et par langue, indépendamment de la réutilisation d'un même modèle.
    def attendues(prefixe, lignes):
        return sorted(f"{prefixe} {langue} {e['id']}.{e['etape'] - 1} {e['commande']}"
                      for langue in ("fr", "en") for e in lignes)
    for prefixe, lignes in (("OK modèle", acquis13), ("OK P14", nouvelles)):
        traces = sorted(l for l in journal.splitlines() if l.startswith(prefixe))
        verifier(traces == attendues(prefixe, lignes),
                 f"Traces {prefixe} manquantes, répétées ou incohérentes ({len(traces)}/{2 * len(lignes)})")


def bilan(avant, apres, couverture, reference, journal):
    a, b = indexer(avant), indexer(apres)
    acquis, profils = lire_parcours(journal)
    base = reference["acquis"]
    verifier(reference["apres"] == avant["revision"], "Révision P1.3 incohérente")
    verifier(len(base) == len(set(base)) == 45 and set(base) <= set(acquis) <= set(b),
             "Acquis P1.3 manquants ou ID inconnu")
    infos = {l["id"]: l for l in couverture["lecons"]}
    verifier(a.keys() == b.keys() == set(infos) | set(couverture["validationsP1"]),
             "Catalogue différent de la couverture P1")
    restants, acquis_refuses, retablis, reculs, modifications = [], [], [], [], []
    refus, anciens = [], []
    for ident, l in b.items():
        ancien = a[ident]
        chapitre = l["chapitre"]
        verifier(chapitre == ancien["chapitre"] and len(l["etapes"]) == len(ancien["etapes"]),
                 "Structure de leçon modifiée " + ident)
        blocages, admis = [], []
        for i, (old, e) in enumerate(zip(ancien["etapes"], l["etapes"]), 1):
            ligne = dict(id=ident, etape=i, **e)
            if ident not in base and old["classe"] == REFUS:
                anciens.append(dict(id=ident, etape=i, **old))
            if old["commande"] != e["commande"]:
                modifications.append(dict(ligne, avant=old["commande"]))
            elif old["classe"] == REFUS and e["classe"] != REFUS:
                retablis.append(ligne)
            elif old["classe"] != REFUS and e["classe"] == REFUS:
                reculs.append(ligne)
            if e["classe"] == REFUS:
                if ident in acquis:
                    acquis_refuses.append(ligne)
                else:
                    blocages.append(ligne)
                    refus.append(ligne)
            else:
                admis.append(ligne)
        if ident not in acquis:
            info = infos[ident]
            restants.append(dict(id=ident, chapitre=chapitre, titre=l["titre"], titres=info["titres"],
                                 anterieuresManquantes=[x for x in info["anterieures"] if x not in acquis],
                                 refus=blocages, admis=admis))
    filtres = {}
    for cle, nom in FILTRES.items():
        lignes = [x for x in retablis if x["classe"] == cle]
        filtres[nom] = dict(mesures(lignes), detail=regrouper(lignes))
    # Croiser les nouveaux modèles admis avec les commandes effectivement jouées dans les deux langues.
    joues = [e for e in retablis if e["id"] in acquis]
    hors_parcours = [e for e in retablis if e["id"] not in acquis]
    historiques = [e for e in reference["etapesRetablies"] if e["id"] in base]
    verifier(mesures(historiques) == reference["joues"], "Traces de référence P1.3 incohérentes")
    verifier_traces(journal, historiques, joues)
    verifier(mesures(anciens) == reference["refusRestants"], "Refus P1.3 incohérents")
    return dict(joues=mesures(joues), tracesP13=mesures(historiques), horsParcours=hors_parcours, avant=avant["revision"], apres=apres["revision"], profils=profils, acquis=acquis,
                nouveaux=[x for x in acquis if x not in base], refusAcquis=acquis_refuses,
                refusRestantsAvant=mesures(anciens), refusRestants=mesures(refus),
                retablis=mesures(retablis), parFiltre=filtres, etapesRetablies=retablis,
                reculs=reculs, modelesModifies=modifications, priorites=regrouper(refus),
                portesReference=couverture["portes"], referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def code(s):
    return "<code>" + html.escape(s).replace("|", "&#124;").replace("\n", "<br>") + "</code>"


def detail(lignes):
    return "<br>".join(f"{x['etape']}. {code(x['commande'])}"
                       + (" (échec attendu)" if x["echecAttendu"] else "")
                       + (" (expert)" if x["expert"] else "") for x in lignes)


def rapport(d):
    r, a, b = d["retablis"], d["refusRestantsAvant"], d["refusRestants"]
    noms = ", ".join
    lignes = [
        "# Termina · Bilan Android P1.4", "",
        f"Inventaires `{d['avant']}` → `{d['apres']}`. L’œuf et les entrées hors chapitres sont exclus.", "",
        f"Deux parcours JVM identiques ({'FR et EN' if all(d['profils']) else 'langues non attestées'}) "
        f"couvrent **{len(d['acquis'])}/165 leçons**, dont {len(d['nouveaux'])} nouvelles depuis P1.3. "
        f"Il reste **{len(d['restants'])} leçons**, dont {len(d['sansRefus'])} sans refus du filtre.", "",
        "Acquis du parcours · " + noms(d["acquis"]), "",
        "Nouveaux acquis · " + (noms(d["nouveaux"]) or "aucun"), "",
        "Leçons sans refus encore à tester · " + (noms(d["sansRefus"]) or "aucune"), "",
        f"Les refus hors acquis passent de {a['etapes']} à {b['etapes']} étapes. "
        f"Il reste {b['modeles']} modèles distincts dans {b['lecons']} leçons avec refus.", "",
        "## Simulations vérifiées sur les deux parcours", "",
        f"Les {d['tracesP13']['etapes']} étapes de P1.3 sont revérifiées séparément et exclues du gain P1.4.", "",
        f"{d['joues']['etapes']} étapes auparavant refusées ont été franchies dans les deux langues. "
        f"Elles utilisent {d['joues']['modeles']} modèles de saisie distincts et {d['joues']['commandes']} "
        "premiers mots différents. Les réponses aux modèles à compléter sont résolues pendant le test.", "",
        "Autres occurrences admises par le filtre, hors parcours vérifié · " +
        (", ".join(x["id"] + " " + code(x["commande"]) for x in d["horsParcours"]) or "aucune"), "",
        "## Changements de filtre dans les 165 leçons", "",
        f"{r['etapes']} étapes dans {r['lecons']} leçons, {r['commandes']} commandes et {r['modeles']} modèles "
        "distincts passent de refusé à admis. Une commande désigne le premier mot. Un modèle est la ligne "
        "complète, arguments et opérateurs inclus. Les lignes modifiées sont comptées séparément.", "",
        f"Retours au refus · {len(d['reculs'])}. Modèles modifiés · {len(d['modelesModifies'])}.", ""]
    for x in d["reculs"] + d["modelesModifies"]:
        lignes.append(f"- {x['id']} · {x['etape']} · " + (code(x["avant"]) + " → " if "avant" in x else "retour au refus · ") + code(x["commande"]))
    for nom, g in d["parFiltre"].items():
        lignes += ["", f"### {nom}", "",
                   f"Étapes · {g['etapes']} | Commandes · {g['commandes']} | Modèles distincts · {g['modeles']}", ""]
        for x in g["detail"]:
            lignes.append(f"- {code(x['commande'])} · {noms(x['lecons'])} · " + noms(map(code, x["modeles"])))
    lignes += ["", "## Limites et refus dans les acquis", "",
               "Le script lit les preuves sans exécuter les modèles. Le filtre ignore le dossier courant, "
               "les fichiers et l’état du scénario. En P1.2, la ligne <code>ss -tln</code> de cit16 était "
               "admise par le filtre puis refusée hors Port. Son comportement doit être vérifié dans sa scène. "
               "Un échec attendu exige aussi une réponse pédagogique. Aucun rendu Android vérifié ici.", ""]
    for x in d["refusAcquis"]:
        lignes.append(f"- {x['id']} · {detail([x])}")
    lignes += ["", "## Priorités par nombre de leçons restantes touchées", "",
               "Le classement mesure la réutilisation possible, sans prédire le nombre de leçons débloquées. "
               "Les groupes peuvent se recouvrir. Prévoir des simulations locales pour les effets externes.", "",
               "| Premier mot | Leçons | Étapes | Modèles distincts |", "|---|---:|---:|---:|"]
    for x in d["priorites"]:
        lignes.append(f"| {code(x['commande'])} | {len(x['lecons'])} | {x['etapes']} | {len(x['modeles'])} |")
    lignes += ["", "## Blocages par leçon", "",
               f"Les antécédents proviennent de {d['referencePortes']}. La colonne indique le dernier "
               "antécédent manquant dans le chapitre. Les conditions d’accès historiques figurent dans le JSON. "
               "Les numéros d’étape commencent à 1.", "",
               "| Chapitre | ID | Titre FR | Antécédent | Refus du filtre |", "|---|---|---|---|---|"]
    for l in d["restants"]:
        pred = (l["anterieuresManquantes"] or ["—"])[-1]
        titre = html.escape(l["titre"]).replace("|", "&#124;")
        lignes.append(f"| {l['chapitre']} | {l['id']} | {titre} | {pred} | {detail(l['refus']) or 'Aucun, à tester'} |")
    return "\n".join(lignes) + "\n"


def test_reference(avant, couverture, reference, journal):
    d = bilan(avant, avant, couverture, reference, journal)
    verifier(len(d["restants"]) == 120 and d["refusRestants"]["etapes"] == 549
             and not d["etapesRetablies"] and not d["nouveaux"], "Référence P1.3 inattendue")
    # Cas synthétique en mémoire : une étape nouvelle jouée dans les deux langues.
    apres = json.loads(json.dumps(avant))
    e = indexer(apres)["coeur0"]["etapes"][1]
    verifier(e["classe"] == REFUS and e["commande"] == "rev message_brouille.txt", "Témoin inattendu")
    e["classe"] = "exercice"
    lignes = journal.splitlines()
    for i, l in enumerate(lignes):
        if l.startswith("OK parcours : "):
            lignes[i] += ", coeur0"
    trace = "OK P14 fr coeur0.1 rev message_brouille.txt"
    temoin = "\n".join(lignes + [trace, trace.replace(" fr ", " en ")])
    positif = bilan(avant, apres, couverture, reference, temoin)
    verifier(positif["joues"]["etapes"] == 1 and positif["nouveaux"] == ["coeur0"],
             "Témoin positif incorrect")
    for faux in ("", trace + " ", trace + "\n" + trace, trace.replace(".1 ", ".2 "),
                 trace.replace(" fr ", " en "), trace.replace("rev ", "cat ")):
        try:
            bilan(avant, apres, couverture, reference, temoin.replace(trace, faux))
        except ValueError as erreur:
            verifier("Traces OK P14" in str(erreur), str(erreur))
        else:
            raise ValueError("Témoin négatif accepté")
    return d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for version in ("p12", "p13", "p14"):
        parser.add_argument("--" + version, type=Path, default=RACINE / version)
    parser.add_argument("--test-p13", action="store_true")
    args = parser.parse_args()
    cible = args.p13 if args.test_p13 else args.p14
    sources = dict(avant=args.p13 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", bilanP13=args.p13 / "bilan.json",
                   parcours=cible / "parcours-final.log")
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    empreintes = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    avant, apres, couverture, reference = (json.loads(fichiers[k]) for k in
                                         ("avant", "apres", "couverture", "bilanP13"))
    verifier(empreintes["avant"] == reference["sha256"]["apres"]
             and empreintes["couverture"] == reference["sha256"]["couverture"],
             "Empreinte d’une source P1.3 incohérente")
    journal = fichiers["parcours"].decode()
    if args.test_p13:
        d = test_reference(avant, couverture, reference, journal)
    else:
        verifier(cible.resolve() not in (args.p12.resolve(), args.p13.resolve()),
                 "Dossier cible confondu avec une référence")
        d = bilan(avant, apres, couverture, reference, journal)
        d["sha256"] = empreintes
        md = rapport(d)
        (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("Test P1.3" if args.test_p13 else "Bilan P1.4", len(d["acquis"]), "acquis,",
          len(d["restants"]), "restants, refus", d["refusRestants"], "rétablis", d["retablis"])


if __name__ == "__main__":
    main()

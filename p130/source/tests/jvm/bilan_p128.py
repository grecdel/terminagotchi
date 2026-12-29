"""Bilan Android P1.28. --test-p127 rejoue les témoins en mémoire sans écrire."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import bilan_p14 as p14
import bilan_p15 as p15
import bilan_p16 as p16
import bilan_p17 as p17
import bilan_p18 as p18
import bilan_p19 as p19
import bilan_p110 as p110
import bilan_p111 as p111
import bilan_p112 as p112
import bilan_p113 as p113
import bilan_p114 as p114
import bilan_p115 as p115
import bilan_p116 as p116
import bilan_p117 as p117
import bilan_p118 as p118
import bilan_p119 as p119
import bilan_p120 as p120
import bilan_p121 as p121
import bilan_p122 as p122
import bilan_p123 as p123
import bilan_p124 as p124
import bilan_p125 as p125
import bilan_p126 as p126
import bilan_p127 as p127

BASE = "4a4a45ee026c7acce82bbd94ec1c1aeac5259388"
MOTS = {
    "cr7": "sac possible suite certain",
    "cr8": "promesse preuve",
    "cr9": "date source compte",
    "cr10": "origine citation contexte omission rumeur correction nuance",
    "cr11": "temoins doublon ecart bilan",
}
ACTIONS = {ident: [f"crypte {mot} ?" for mot in mots.split()] for ident, mots in MOTS.items()}
CLASSES = {"cr7": [p14.REFUS] * 4, "cr8": [p14.REFUS] * 2,
           "cr9": ["exercice"] + [p14.REFUS] * 2, "cr10": ["exercice"] + [p14.REFUS] * 6,
           "cr11": [p14.REFUS] * 4}
CIBLES = list(ACTIONS)
verifier = p14.verifier


def sans_anciens_modeles(doc):
    lecons = []
    for lecon in doc["lecons"]:
        if lecon["id"] in CIBLES:
            lecon = dict(lecon, etapes=[dict(classe=e["classe"], commande="[masqué]")
                                        for e in lecon["etapes"]])
        lecons.append(lecon)
    return dict(doc, lecons=lecons)


def traces_p128(etapes):
    return sorted(f"OK P128 {langue} {e['id']}.{e['etape']-1} {e['commande']}"
                  for langue in ("fr", "en") for e in etapes)


def bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125, ref126, ref127, journal):
    a, b = p14.indexer(sans_anciens_modeles(avant)), p14.indexer(apres)
    acquis, profils = p14.lire_parcours(journal)
    base = ref127["acquis"]
    refs = (ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125, ref126, ref127)
    verifier(ref127["apres"] == avant["revision"] and
             all(x["apres"] == y["avant"] for x, y in zip(refs, refs[1:])),
             "Révisions historiques incohérentes")
    verifier(len(base) == len(set(base)) == 157 and not set(CIBLES).intersection(base)
             and base[-1] == "cr6" and acquis == base + CIBLES, "157 acquis puis cr7 à cr11 requis")
    infos = {x["id"]: x for x in couverture["lecons"]}
    verifier(a.keys() == b.keys() == set(infos) | set(couverture["validationsP1"]),
             "Catalogue différent de la couverture P1")
    historiques = []
    for n, ref in enumerate(refs, 3):
        cle = "etapesAdaptees" if n >= 26 else "etapesRetablies"
        valides = [e for e in ref[cle] if e["id"] in ref["acquis"]]
        verifier(p14.mesures(valides) == ref["joues"], "Référence historique incomplète")
        historiques.append(valides)
    p14.verifier_traces(journal, historiques[0], historiques[1])
    generateurs = (p15.traces_p15, p16.traces_p16, p17.traces_p17,
                   p18.traces_p18, p19.traces_p19, p110.traces_p110, p111.traces_p111, p112.traces_p112,
                   p113.traces_p113, p114.traces_p114, p115.traces_p115, p116.traces_p116, p117.traces_p117, p118.traces_p118, p119.traces_p119, p120.traces_p120, p121.traces_p121, p122.traces_p122, p123.traces_p123, p124.traces_p124, p125.traces_p125, p126.traces_p126, p127.traces_p127)
    for n, generer in enumerate(generateurs, 5):
        verifier(sorted(l for l in journal.splitlines() if l.startswith(f"OK P1{n}")) ==
                 generer(historiques[n - 3]), f"Traces P1.{n} inexactes ou incomplètes")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK refus fo4 ")) ==
             ["OK refus fo4 en doom", "OK refus fo4 fr doom"], "Traces de refus fo4 absentes")
    refus, refus_acquis, joues, restants = [], [], [], []
    for ident, lecon in b.items():
        source = a[ident]
        verifier(source["chapitre"] == lecon["chapitre"] and
                 len(source["etapes"]) == len(lecon["etapes"]), "Structure modifiée " + ident)
        blocages = 0
        for i, (old, new) in enumerate(zip(source["etapes"], lecon["etapes"]), 1):
            ligne = dict(new, id=ident, etape=i)
            if ident in ACTIONS:
                verifier(len(lecon["etapes"]) == len(ACTIONS[ident])
                         and old["classe"] == CLASSES[ident][i-1]
                         and new["commande"] == ACTIONS[ident][i-1]
                         and new["classe"] == "locale" and new["reseauFacultatif"] is False
                         and new["echecAttendu"] is False, f"Adaptation incorrecte {ident}.{i-1}")
                joues.append(dict(ligne, classeAvant=old["classe"]))
            else:
                verifier(old == new, f"Étape hors adaptation modifiée {ident}.{i-1}")
            if new["classe"] == p14.REFUS:
                if ident in acquis:
                    refus_acquis.append(ligne)
                else:
                    blocages += 1
                    refus.append(ligne)
        if ident not in acquis:
            restants.append(dict(id=ident, titre=lecon["titre"], refus=blocages))
    verifier(len(joues) == 20 and len(refus) == ref127["refusRestants"]["etapes"] - 18,
             "Vingt adaptations attendues")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P128")) == traces_p128(joues),
             "Traces P1.28 inexactes ou incomplètes")
    filtres = {}
    for cle, nom in p14.FILTRES.items():
        lignes = [x for x in joues if x["classe"] == cle]
        filtres[nom] = dict(p14.mesures(lignes), detail=p14.regrouper(lignes))
    return dict(baseCode=BASE, avant=avant["revision"], apres=apres["revision"], profils=profils, acquis=acquis,
                nouveaux=[x for x in acquis if x not in base], joues=p14.mesures(joues),
                tracesP13=ref13["joues"], tracesP14=ref14["joues"], tracesP15=ref15["joues"],
                tracesP16=ref16["joues"], tracesP17=ref17["joues"], tracesP18=ref18["joues"],
                tracesP19=ref19["joues"], tracesP110=ref110["joues"], tracesP111=ref111["joues"],
                tracesP112=ref112["joues"], tracesP113=ref113["joues"], tracesP114=ref114["joues"],
                tracesP115=ref115["joues"], tracesP116=ref116["joues"], tracesP117=ref117["joues"],
                tracesP118=ref118["joues"], tracesP119=ref119["joues"], tracesP120=ref120["joues"],
                tracesP121=ref121["joues"], tracesP122=ref122["joues"], tracesP123=ref123["joues"],
                tracesP124=ref124["joues"], tracesP125=ref125["joues"], tracesP126=ref126["joues"],
                tracesP127=ref127["joues"], horsParcours=[],
                gardeFo4=dict(index=3, commande="doom", remplacement="forge apercu",
                              resultatAttendu="refus partout", executionVerifiee=True),
                refusAcquis=refus_acquis, refusRestantsAvant=ref127["refusRestants"],
                refusRestants=p14.mesures(refus), retablis=p14.mesures([]), etapesRetablies=[],
                adaptations=p14.mesures(joues), etapesAdaptees=joues, originauxAdmis=0,
                adaptationsSurRefus=sum(e["classeAvant"] == p14.REFUS for e in joues),
                reclassements=[dict(id=e["id"], etape=e["etape"], avant="exercice", apres="locale")
                               for e in joues if e["classeAvant"] == "exercice"], parFiltre=filtres, reculs=[],
                modelesModifies=[dict(id=e["id"], etape=e["etape"], commande=e["commande"],
                                      type="choix de réflexion") for e in joues],
                portesReference=couverture["portes"],
                referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def rapport(d):
    lignes = [
        "# Termina · Bilan Android P1.28", "",
        f"Base de code `{d['baseCode']}`. Inventaires `{d['avant']}` → `{d['apres']}`.", "",
        f"Les parcours JVM français et anglais couvrent **{len(d['acquis'])}/165 leçons**, "
        "dont cinq nouvelles depuis P1.27.", "",
        "Nouveaux acquis · cr7, cr8, cr9, cr10, cr11", "",
        "Vingt choix de réflexion ont été joués en français et en anglais. "
        "Dix-huit étapes étaient auparavant refusées et deux étaient déjà admises. "
        "Tous les choix sont locaux et exigent un succès. Aucun modèle original n’a été rétabli. "
        "Le bilan ignore les anciens modèles de ces cinq leçons.", "",
        "Les traces de P1.3 à P1.27 sont contrôlées séparément et exclues du gain.", "",
        f"Les refus hors acquis passent de {d['refusRestantsAvant']['etapes']} à "
        f"{d['refusRestants']['etapes']}. Il reste {len(d['restants'])} leçons.", "",
        "## Leçons restantes", "", "| ID | Titre FR | Refus |", "|---|---|---:|"]
    for lecon in d["restants"]:
        titre = lecon["titre"].replace("|", "&#124;")
        lignes.append(f"| {lecon['id']} | {titre} | {lecon['refus']} |")
    lignes += ["", "Ce bilan compare des traces de simulations fictives. Il n’exécute aucun modèle "
               "et ne vérifie pas le rendu Android.", ""]
    return "\n".join(lignes)


def temoins(avant, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125, ref126, ref127, journal):
    apres = deepcopy(sans_anciens_modeles(avant))
    idx = p14.indexer(apres)
    lignes = []
    for ident in CIBLES:
        for i, e in enumerate(idx[ident]["etapes"], 1):
            e.update(classe="locale", commande=ACTIONS[ident][i-1], echecAttendu=False, reseauFacultatif=False)
            lignes.append(dict(e, id=ident, etape=i))
    texte = "\n".join([l + ", " + ", ".join(CIBLES) if l.startswith("OK parcours : ") else l
                       for l in journal.splitlines()] + traces_p128(lignes))

    def essai(log):
        return bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125, ref126, ref127, log)

    d = essai(texte)
    md = rapport(d)
    verifier("dont cinq nouvelles depuis P1.27" in md and "Nouveaux acquis · cr7, cr8, cr9, cr10, cr11" in md
             and "Vingt choix de réflexion" in md, "Accord incorrect")
    verifier(d["joues"] == d["adaptations"] == dict(etapes=20, modeles=20, commandes=1, lecons=5)
             and d["refusRestants"]["etapes"] == sum(x["refus"] for x in d["restants"]) == 11
             and len(d["restants"]) == 3 and "162/165" in md
             and d["nouveaux"] == CIBLES and len(d["modelesModifies"]) == 20
             and d["adaptationsSurRefus"] == 18 and len(d["reclassements"]) == 2
             and not d["etapesRetablies"] and not d["originauxAdmis"], "Comptage incorrect")
    try:
        essai(texte.replace(", cr7, cr8, cr9", ", cr8, cr7, cr9"))
    except ValueError as err:
        verifier("157 acquis" in str(err), str(err))
    else:
        raise ValueError("Ordre inversé accepté")
    historique_invalide = sans_anciens_modeles(avant)
    p14.indexer(historique_invalide)["cr9"]["etapes"][0]["classe"] = p14.REFUS
    try:
        bilan(historique_invalide, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19,
              ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120,
              ref121, ref122, ref123, ref124, ref125, ref126, ref127, texte)
    except ValueError as err:
        verifier("Adaptation incorrecte cr9.0" in str(err), str(err))
    else:
        raise ValueError("Classe historique incorrecte acceptée")
    mutations = [(ident, i, "commande", "autre") for ident in CIBLES for i in range(len(ACTIONS[ident]))]
    mutations += [("cr10", 6, "echecAttendu", True), ("cr7", 0, "classe", p14.REFUS),
                  ("cr9", 0, "classe", "exercice"), ("cr8", 1, "reseauFacultatif", True),
                  ("cit16", 0, "commande", "autre"), ("cr3", 3, "classe", "exercice"),
                  ("cr6", 6, "commande", "autre")]
    for ident, i, champ, valeur in mutations:
        entree = idx[ident]["etapes"][i]
        ancien = entree[champ]
        entree[champ] = valeur
        try:
            essai(texte)
        except ValueError:
            pass
        else:
            raise ValueError("Mutation invalide acceptée")
        finally:
            entree[champ] = ancien
    trace = "OK P128 fr cr7.0 crypte sac ?"
    cas = [texte.replace(trace, x) for x in ("", trace + " ", trace.replace(".0 ", ".1 "),
                                              trace.replace(" fr ", " en "), trace + "\n" + trace)]
    cas += [texte.replace(prefixe, "", 1) for prefixe in
            ("OK modèle fr ", "OK P14 en ", "OK P15 fr ", "OK P16 en ", "OK P17 fr ", "OK P18 en ", "OK P19 fr ", "OK P110 en ", "OK P111 fr ", "OK P112 en ", "OK P113 fr ", "OK P114 en ", "OK P115 fr ", "OK P116 en ", "OK P117 fr ", "OK P118 en ", "OK P119 fr ", "OK P120 en ", "OK P121 fr ", "OK P122 en ", "OK P123 fr ", "OK P124 en ", "OK P125 fr ", "OK P126 en ", "OK P127 fr ")]
    cas.append(texte.replace("OK P128 en cr11.3 crypte bilan ?", ""))
    cas.append(texte.replace("OK P128 fr cr10.0 crypte origine ?", "OK P128 fr cr10.0 crypte origine"))
    cas.append(texte.replace("OK refus fo4 en doom", ""))
    for faux in cas:
        try:
            essai(faux)
        except ValueError as err:
            verifier("Traces" in str(err), str(err))
        else:
            raise ValueError("Trace invalide acceptée")
    print("P1.27 vérifié, 1 témoin positif et", len(cas) + len(mutations) + 2, "négatifs en mémoire.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in (*range(12, 20), *range(110, 129)):
        parser.add_argument(f"--p{n}", type=Path, default=p14.RACINE / f"p{n}")
    parser.add_argument("--test-p127", action="store_true")
    args = parser.parse_args()
    cible = args.p127 if args.test_p127 else args.p128
    historiques = {f"bilanP{n}": getattr(args, f"p{n}") / "bilan.json" for n in (*range(13, 20), *range(110, 128))}
    sources = dict(avant=args.p127 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", parcours=cible / "parcours-final.log",
                   **historiques)
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    a, b, c = (json.loads(fichiers[k]) for k in ("avant", "apres", "couverture"))
    refs = [json.loads(fichiers[k]) for k in historiques]
    for k in ("avant", "couverture", *list(historiques)[:-1]):
        verifier(sha[k] == refs[-1]["sha256"]["apres" if k == "avant" else k], "Source incohérente " + k)
    journal = fichiers["parcours"].decode()
    if args.test_p127:
        verifier(sha["parcours"] == refs[-1]["sha256"]["parcours"], "Journal P1.27 incohérent")
        temoins(a, c, *refs, journal)
        return
    verifier(cible.resolve() not in {getattr(args, f"p{n}").resolve() for n in (*range(12, 20), *range(110, 128))},
             "Cible historique")
    d = bilan(a, b, c, *refs, journal)
    d["sha256"] = sha
    md = rapport(d)
    (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("P1.28", len(d["acquis"]), "acquis, étapes jouées", d["joues"], "refus", d["refusRestants"])


if __name__ == "__main__":
    main()

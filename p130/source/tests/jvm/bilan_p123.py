"""Bilan Android P1.23. --test-p122 rejoue les témoins en mémoire sans écrire."""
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

BASE = "e8b33b7a427be5aa7a5267541f11086787dfa445"
CIBLES = ["cit12"]
verifier = p14.verifier


def traces_p123(etapes):
    return sorted(f"OK P123 {langue} {e['id']}.{e['etape']-1} {e['commande']}"
                  for langue in ("fr", "en") for e in etapes)


def bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, journal):
    a, b = p14.indexer(avant), p14.indexer(apres)
    acquis, profils = p14.lire_parcours(journal)
    base = ref122["acquis"]
    refs = (ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122)
    verifier(ref122["apres"] == avant["revision"] and
             all(x["apres"] == y["avant"] for x, y in zip(refs, refs[1:])),
             "Révisions historiques incohérentes")
    verifier(len(base) == len(set(base)) == 147 and not set(CIBLES).intersection(base)
             and acquis == base + CIBLES, "147 acquis et la leçon cit12 requis")
    infos = {x["id"]: x for x in couverture["lecons"]}
    verifier(a.keys() == b.keys() == set(infos) | set(couverture["validationsP1"]),
             "Catalogue différent de la couverture P1")
    historiques = []
    for ref in refs:
        valides = [e for e in ref["etapesRetablies"] if e["id"] in ref["acquis"]]
        verifier(p14.mesures(valides) == ref["joues"], "Référence historique incomplète")
        historiques.append(valides)
    p14.verifier_traces(journal, historiques[0], historiques[1])
    generateurs = (p15.traces_p15, p16.traces_p16, p17.traces_p17,
                   p18.traces_p18, p19.traces_p19, p110.traces_p110, p111.traces_p111, p112.traces_p112,
                   p113.traces_p113, p114.traces_p114, p115.traces_p115, p116.traces_p116, p117.traces_p117, p118.traces_p118, p119.traces_p119, p120.traces_p120, p121.traces_p121, p122.traces_p122)
    for n, generer in enumerate(generateurs, 5):
        verifier(sorted(l for l in journal.splitlines() if l.startswith(f"OK P1{n}")) ==
                 generer(historiques[n - 3]), f"Traces P1.{n} inexactes ou incomplètes")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK refus fo4 ")) ==
             ["OK refus fo4 en doom", "OK refus fo4 fr doom"], "Traces de refus fo4 absentes")
    reclassements = []
    anciens, refus, refus_acquis, retablis, restants = [], [], [], [], []
    for ident, lecon in b.items():
        source = a[ident]
        verifier(source["chapitre"] == lecon["chapitre"] and
                 len(source["etapes"]) == len(lecon["etapes"]), "Structure modifiée " + ident)
        blocages, admis = [], []
        for i, (old, new) in enumerate(zip(source["etapes"], lecon["etapes"]), 1):
            ligne = dict(new, id=ident, etape=i)
            verifier(old["commande"] == new["commande"], f"Modèle modifié {ident}.{i-1}")
            verifier(old["reseauFacultatif"] == new["reseauFacultatif"], f"Dérogation modifiée {ident}.{i-1}")
            verifier(new["commande"] != "doom" or new["classe"] == p14.REFUS,
                     f"doom admis en {ident}.{i-1}")
            if old["classe"] == p14.REFUS:
                if ident not in base:
                    anciens.append(dict(old, id=ident, etape=i))
                if new["classe"] != p14.REFUS:
                    retablis.append(ligne)
            else:
                verifier(new["classe"] != p14.REFUS, f"Retour au refus {ident}.{i-1}")
                if old["classe"] != new["classe"]:
                    reclassements.append(dict(id=ident, etape=i, commande=new["commande"],
                                               avant=old["classe"], apres=new["classe"]))
            if new["classe"] == p14.REFUS:
                if ident in acquis:
                    refus_acquis.append(ligne)
                else:
                    blocages.append(ligne)
                    refus.append(ligne)
            else:
                admis.append(ligne)
        if ident not in acquis:
            info = infos[ident]
            restants.append(dict(id=ident, chapitre=lecon["chapitre"], titre=lecon["titre"],
                                 titres=info["titres"], refus=blocages, admis=admis,
                                 anterieuresManquantes=[x for x in info["anterieures"] if x not in acquis]))
    verifier(p14.mesures(anciens) == ref122["refusRestants"], "Refus P1.22 incohérents")
    verifier(not reclassements, "Reclassement inattendu")
    verifier(all(e["classe"] == "locale" for e in retablis), "Commande rétablie hors Commandes.locale")
    joues = [e for e in retablis if e["id"] in CIBLES]
    verifier(len(retablis) == len(joues), "Admission imprévue hors cit12")
    verifier([sum(e["id"] == ident for e in joues) for ident in CIBLES] == [3]
             and not any(e["id"] in CIBLES for e in refus_acquis),
             "3 étapes de la Citadelle attendues sans refus résiduel")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P123")) == traces_p123(joues),
             "Traces P1.23 inexactes ou incomplètes")
    filtres = {}
    for cle, nom in p14.FILTRES.items():
        lignes = [x for x in retablis if x["classe"] == cle]
        filtres[nom] = dict(p14.mesures(lignes), detail=p14.regrouper(lignes))
    return dict(baseCode=BASE, avant=avant["revision"], apres=apres["revision"], profils=profils, acquis=acquis,
                nouveaux=[x for x in acquis if x not in base], joues=p14.mesures(joues),
                tracesP13=ref13["joues"], tracesP14=ref14["joues"], tracesP15=ref15["joues"],
                tracesP16=ref16["joues"], tracesP17=ref17["joues"], tracesP18=ref18["joues"],
                tracesP19=ref19["joues"], tracesP110=ref110["joues"], tracesP111=ref111["joues"],
                tracesP112=ref112["joues"], tracesP113=ref113["joues"], tracesP114=ref114["joues"],
                tracesP115=ref115["joues"], tracesP116=ref116["joues"], tracesP117=ref117["joues"],
                tracesP118=ref118["joues"], tracesP119=ref119["joues"], tracesP120=ref120["joues"],
                tracesP121=ref121["joues"], tracesP122=ref122["joues"], horsParcours=[],
                gardeFo4=dict(index=3, commande="doom", remplacement="forge apercu",
                              resultatAttendu="refus partout", executionVerifiee=True),
                refusAcquis=refus_acquis, refusRestantsAvant=p14.mesures(anciens),
                refusRestants=p14.mesures(refus), retablis=p14.mesures(retablis),
                reclassements=reclassements,
                parFiltre=filtres, etapesRetablies=retablis, reculs=[], modelesModifies=[],
                priorites=p14.regrouper(refus), portesReference=couverture["portes"],
                referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def rapport(d):
    historiques = [f"{d[f'tracesP1{n}']['etapes']} de P1.{n}" for n in range(4, 23)]
    return (p14.rapport(d)
            .replace("Bilan Android P1.4", "Bilan Android P1.23")
            .replace("dont 1 nouvelles depuis P1.3", "dont une nouvelle depuis P1.22")
            .replace("Nouveaux acquis ·", "Nouvel acquis ·")
            .replace("3 étapes dans 1 leçons", "3 étapes dans une leçon")
            .replace("étapes de P1.3 sont", "étapes de P1.3, les " + ", les ".join(historiques[:-1])
                     + " et les " + historiques[-1] + " sont")
            .replace("du gain P1.4.", "du gain P1.23.")
            + f"\nBase de code `{d['baseCode']}`. Chaque étape auparavant refusée produit une seule trace "
              "par langue. Les trois étapes rétablies de cit12 passent par "
              "Commandes.locale. Le bilan compare les traces sans exécuter les modèles.\n")


def temoins(avant, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, journal):
    apres = deepcopy(avant)
    idx = p14.indexer(apres)
    lignes = []
    for ident in CIBLES:
        for i, e in enumerate(idx[ident]["etapes"], 1):
            if e["classe"] == p14.REFUS:
                e["classe"] = "locale"
                lignes.append(dict(e, id=ident, etape=i))
    texte = "\n".join([l + ", " + ", ".join(CIBLES) if l.startswith("OK parcours : ") else l
                       for l in journal.splitlines()] + traces_p123(lignes))

    def essai(log):
        return bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, log)

    d = essai(texte)
    md = rapport(d)
    verifier("dont une nouvelle depuis P1.22" in md and "Nouvel acquis · cit12" in md
             and "3 étapes dans une leçon" in md, "Accord incorrect")
    verifier(d["joues"] == dict(etapes=3, modeles=3, commandes=3, lecons=1)
             and d["refusRestants"]["etapes"] == 66 and "148/165" in md
             and d["nouveaux"] == CIBLES and not d["modelesModifies"] and not d["reclassements"],
             "Comptage incorrect")
    try:
        essai(texte.replace(", cit12", ""))
    except ValueError as err:
        verifier("147 acquis" in str(err), str(err))
    else:
        raise ValueError("Parcours sans cit12 accepté")
    mutations = [("cit12", 0, "commande", "autre"), ("cit12", 1, "classe", p14.REFUS),
                 ("cit10", 0, "classe", p14.REFUS), ("cit10", 0, "classe", "locale"),
                 ("cit12", 2, "classe", "exercice"), ("cit12", 1, "reseauFacultatif", True)]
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
    trace = "OK P123 fr cit12.0 " + idx["cit12"]["etapes"][0]["commande"]
    cas = [texte.replace(trace + "\n", x + "\n", 1)
           for x in ("", trace + " ", trace.replace(".0 ", ".1 "),
                     trace.replace(" fr ", " en "), trace + "\n" + trace)]
    cas += [texte.replace(prefixe, "", 1) for prefixe in
            ("OK modèle fr ", "OK P14 en ", "OK P15 fr ", "OK P16 en ", "OK P17 fr ", "OK P18 en ", "OK P19 fr ", "OK P110 en ", "OK P111 fr ", "OK P112 en ", "OK P113 fr ", "OK P114 en ", "OK P115 fr ", "OK P116 en ", "OK P117 fr ", "OK P118 en ", "OK P119 fr ", "OK P120 en ", "OK P121 fr ", "OK P122 en ")]
    cas.append(texte + "\nOK P123 en cit10.0 " + idx["cit10"]["etapes"][0]["commande"])
    cas.append(texte.replace("OK P123 fr cit12.1 ", "OK P123 fr cit12.1 autre "))
    cas.append(texte.replace("OK P123 en cit12.2 ", "OK P123 en cit12.3 "))
    cas.append(texte.replace("OK P123 fr cit12.2 ", "OK P123 fr cit12.1 "))
    cas.append(texte.replace("OK refus fo4 en doom", ""))
    for faux in cas:
        try:
            essai(faux)
        except ValueError as err:
            verifier("Traces" in str(err), str(err))
        else:
            raise ValueError("Trace invalide acceptée")
    print("P1.22 vérifié, 1 témoin positif et", len(cas) + len(mutations) + 1, "négatifs en mémoire.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in (*range(12, 20), *range(110, 124)):
        parser.add_argument(f"--p{n}", type=Path, default=p14.RACINE / f"p{n}")
    parser.add_argument("--test-p122", action="store_true")
    args = parser.parse_args()
    cible = args.p122 if args.test_p122 else args.p123
    historiques = {f"bilanP{n}": getattr(args, f"p{n}") / "bilan.json" for n in (*range(13, 20), *range(110, 123))}
    sources = dict(avant=args.p122 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", parcours=cible / "parcours-final.log",
                   **historiques)
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    a, b, c = (json.loads(fichiers[k]) for k in ("avant", "apres", "couverture"))
    refs = [json.loads(fichiers[k]) for k in historiques]
    for k in ("avant", "couverture", *list(historiques)[:-1]):
        verifier(sha[k] == refs[-1]["sha256"]["apres" if k == "avant" else k], "Source incohérente " + k)
    journal = fichiers["parcours"].decode()
    if args.test_p122:
        verifier(sha["parcours"] == refs[-1]["sha256"]["parcours"], "Journal P1.22 incohérent")
        temoins(a, c, *refs, journal)
        return
    verifier(cible.resolve() not in {getattr(args, f"p{n}").resolve() for n in (*range(12, 20), *range(110, 123))},
             "Cible historique")
    d = bilan(a, b, c, *refs, journal)
    d["sha256"] = sha
    md = rapport(d)
    (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("P1.23", len(d["acquis"]), "acquis, étapes jouées", d["joues"], "refus", d["refusRestants"])


if __name__ == "__main__":
    main()

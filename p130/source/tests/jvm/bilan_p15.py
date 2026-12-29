"""Bilan Android P1.5. --test-p14 rejoue les témoins en mémoire sans écrire."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import bilan_p14 as p14

ATELIER = ["atelier0", "scripts0", "scripts1", "scripts2", "createur0", "createur1", "createur2"]
APERCUS = {("createur0", 1), ("createur1", 2), ("createur2", 2)}
verifier = p14.verifier


def traces_p15(etapes):
    return sorted(f"OK P15 {langue} {e['id']}.{e['etape']-1} {e['commande']}"
                  for langue in ("fr", "en") for e in etapes)


def bilan(avant, apres, couverture, ref13, ref14, journal):
    a, b = p14.indexer(avant), p14.indexer(apres)
    acquis, profils = p14.lire_parcours(journal)
    base = ref14["acquis"]
    verifier(ref14["apres"] == avant["revision"] and ref14["avant"] == ref13["apres"],
             "Références P1.3 et P1.4 incohérentes")
    verifier(len(base) == len(set(base)) == 57 and not set(ATELIER).intersection(base)
             and set(acquis) == set(base + ATELIER), "57 acquis et sept leçons Atelier requis")
    infos = {x["id"]: x for x in couverture["lecons"]}
    verifier(a.keys() == b.keys() == set(infos) | set(couverture["validationsP1"]),
             "Catalogue différent de la couverture P1")
    historiques = []
    for ref in (ref13, ref14):
        valides = [e for e in ref["etapesRetablies"] if e["id"] in ref["acquis"]]
        verifier(p14.mesures(valides) == ref["joues"], "Référence historique incomplète")
        historiques.append(valides)
    p14.verifier_traces(journal, *historiques)
    anciens, refus, refus_acquis, retablis, restants, modifications = [], [], [], [], [], []
    for ident, lecon in b.items():
        source = a[ident]
        verifier(source["chapitre"] == lecon["chapitre"] and
                 len(source["etapes"]) == len(lecon["etapes"]), "Structure modifiée " + ident)
        blocages, admis = [], []
        for i, (old, new) in enumerate(zip(source["etapes"], lecon["etapes"]), 1):
            ligne = dict(new, id=ident, etape=i)
            if (ident, i) in APERCUS:
                verifier(old["commande"] == "doom" and new["commande"] == "apercu"
                         and old["classe"] == p14.REFUS and new["classe"] != p14.REFUS,
                         f"Transition doom vers apercu attendue en {ident}.{i-1}")
                modifications.append(dict(ligne, avant=old["commande"]))
            else:
                verifier(old["commande"] == new["commande"], f"Modèle modifié {ident}.{i-1}")
            verifier(new["commande"] != "doom" or new["classe"] == p14.REFUS,
                     f"doom admis en {ident}.{i-1}")
            if old["classe"] == p14.REFUS:
                if ident not in base:
                    anciens.append(dict(old, id=ident, etape=i))
                if new["classe"] != p14.REFUS:
                    retablis.append(ligne)
            else:
                verifier(new["classe"] != p14.REFUS, f"Retour au refus {ident}.{i-1}")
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
    verifier(p14.mesures(anciens) == ref14["refusRestants"], "Refus P1.4 incohérents")
    joues = [e for e in retablis if e["id"] in ATELIER]
    hors = [e for e in retablis if e["id"] not in ATELIER]
    verifier(len(joues) == 11 and not any(e["id"] in ATELIER for e in refus_acquis),
             "Onze étapes Atelier attendues sans refus résiduel")
    verifier(not hors and len(modifications) == 3, "Transition imprévue hors Atelier")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P15")) == traces_p15(joues),
             "Traces P1.5 inexactes ou incomplètes")
    filtres = {}
    for cle, nom in p14.FILTRES.items():
        lignes = [x for x in retablis if x["classe"] == cle]
        filtres[nom] = dict(p14.mesures(lignes), detail=p14.regrouper(lignes))
    return dict(avant=avant["revision"], apres=apres["revision"], profils=profils, acquis=acquis,
                nouveaux=[x for x in acquis if x not in base], joues=p14.mesures(joues),
                tracesP13=ref13["joues"], tracesP14=ref14["joues"], horsParcours=hors,
                gardeFo4=dict(index=3, commande="doom", admisParFiltre=bool(hors),
                              resultatAttendu="refus partout", executionVerifiee=False),
                refusAcquis=refus_acquis, refusRestantsAvant=p14.mesures(anciens),
                refusRestants=p14.mesures(refus), retablis=p14.mesures(retablis),
                parFiltre=filtres, etapesRetablies=retablis, reculs=[], modelesModifies=modifications,
                priorites=p14.regrouper(refus), portesReference=couverture["portes"],
                referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def rapport(d):
    return (p14.rapport(d).replace("Bilan Android P1.4", "Bilan Android P1.5")
            .replace("nouvelles depuis P1.3", "nouvelles depuis P1.4")
            .replace("étapes de P1.3 sont", f"étapes de P1.3 et les {d['tracesP14']['etapes']} de P1.4 sont")
            .replace("du gain P1.4.", "du gain P1.5.")
            .replace("Les lignes modifiées sont comptées séparément.",
                     "Les trois transitions de doom vers apercu sont incluses une fois dans les onze étapes.")
            .replace("## Changements de filtre", "Dans fo4, étape 4, <code>doom</code> reste refusé au filtre. "
                     "Cette occurrence reste hors parcours. "
                     "Le parcours teste aussi le refus de cette commande avant et pendant l’Atelier.\n\n## Changements de filtre"))


def temoins(avant, couverture, ref13, ref14, journal):
    apres = deepcopy(avant)
    idx = p14.indexer(apres)
    lignes = []
    for ident in ATELIER:
        for i, e in enumerate(idx[ident]["etapes"], 1):
            if e["classe"] == p14.REFUS:
                if (ident, i) in APERCUS:
                    e["commande"] = "apercu"
                e["classe"] = "locale"
                lignes.append(dict(e, id=ident, etape=i))
    traces = traces_p15(lignes)
    texte = "\n".join([l + ", " + ", ".join(ATELIER) if l.startswith("OK parcours : ") else l
                       for l in journal.splitlines()] + traces)

    def essai(log):
        return bilan(avant, apres, couverture, ref13, ref14, log)

    d = essai(texte)
    verifier(d["joues"]["etapes"] == 11 and d["joues"]["modeles"] == 9
             and len(d["modelesModifies"]) == 3 and not d["horsParcours"], "Comptage incorrect")
    verifier("64/165" in rapport(d), "Rapport incomplet")
    for entree, champ, valeur in ((idx["fo4"]["etapes"][3], "classe", "locale"),
                                   (idx["createur0"]["etapes"][0], "commande", "doom")):
        ancien = entree[champ]
        entree[champ] = valeur
        try:
            essai(texte)
        except ValueError as err:
            verifier("doom" in str(err), str(err))
        else:
            raise ValueError("Admission de doom acceptée")
        finally:
            entree[champ] = ancien
    trace = next(t for t in traces if t.startswith("OK P15 fr scripts0.0 "))
    cas = [texte.replace(trace, x) for x in ("", trace + " ", trace.replace(".0 ", ".1 "),
                                             trace.replace(" fr ", " en "), trace + "\n" + trace)]
    cas += [texte.replace("OK modèle fr ", "", 1), texte.replace("OK P14 en ", "", 1),
            texte + "\nOK P15 fr fo4.3 doom",
            texte.replace("OK P15 fr createur0.0 apercu", "OK P15 fr createur0.0 doom")]
    for faux in cas:
        try:
            essai(faux)
        except ValueError as err:
            verifier("Traces" in str(err), str(err))
        else:
            raise ValueError("Trace invalide acceptée")
    print("P1.4 vérifié, 1 témoin positif et", len(cas) + 2, "négatifs en mémoire.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for nom in ("p12", "p13", "p14", "p15"):
        parser.add_argument("--" + nom, type=Path, default=p14.RACINE / nom)
    parser.add_argument("--test-p14", action="store_true")
    args = parser.parse_args()
    cible = args.p14 if args.test_p14 else args.p15
    sources = dict(avant=args.p14 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", bilanP13=args.p13 / "bilan.json",
                   bilanP14=args.p14 / "bilan.json", parcours=cible / "parcours-final.log")
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    a, b, c, r13, r14 = (json.loads(fichiers[k]) for k in ("avant","apres","couverture","bilanP13","bilanP14"))
    for k in ("avant", "couverture", "bilanP13"):
        verifier(sha[k] == r14["sha256"]["apres" if k == "avant" else k], "Source incohérente " + k)
    journal = fichiers["parcours"].decode()
    if args.test_p14:
        verifier(sha["parcours"] == r14["sha256"]["parcours"], "Journal P1.4 incohérent")
        temoins(a, c, r13, r14, journal)
        return
    verifier(cible.resolve() not in {p.resolve() for p in (args.p12,args.p13,args.p14)}, "Cible historique")
    d = bilan(a, b, c, r13, r14, journal)
    d["sha256"] = sha
    md = rapport(d)
    (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("P1.5", len(d["acquis"]), "acquis, étapes jouées", d["joues"], "refus", d["refusRestants"])


if __name__ == "__main__":
    main()

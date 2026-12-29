"""Bilan Android P1.8. --test-p17 rejoue les témoins en mémoire sans écrire."""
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

CIBLES = ["fo4", "fo5", "fo6", "fo7"]
verifier = p14.verifier


def traces_p18(etapes):
    return sorted(f"OK P18 {langue} {e['id']}.{e['etape']-1} {e['commande']}"
                  for langue in ("fr", "en") for e in etapes)


def bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, journal):
    a, b = p14.indexer(avant), p14.indexer(apres)
    acquis, profils = p14.lire_parcours(journal)
    base = ref17["acquis"]
    refs = (ref13, ref14, ref15, ref16, ref17)
    verifier(ref17["apres"] == avant["revision"] and
             all(x["apres"] == y["avant"] for x, y in zip(refs, refs[1:])),
             "Révisions historiques incohérentes")
    verifier(len(base) == len(set(base)) == 76 and not set(CIBLES).intersection(base)
             and acquis == base + CIBLES, "76 acquis et quatre leçons Forge requis")
    infos = {x["id"]: x for x in couverture["lecons"]}
    verifier(a.keys() == b.keys() == set(infos) | set(couverture["validationsP1"]),
             "Catalogue différent de la couverture P1")
    historiques = []
    for ref in refs:
        valides = [e for e in ref["etapesRetablies"] if e["id"] in ref["acquis"]]
        verifier(p14.mesures(valides) == ref["joues"], "Référence historique incomplète")
        historiques.append(valides)
    p14.verifier_traces(journal, historiques[0], historiques[1])
    for n, generer in enumerate((p15.traces_p15, p16.traces_p16, p17.traces_p17), 15):
        verifier(sorted(l for l in journal.splitlines() if l.startswith(f"OK P{n}")) ==
                 generer(historiques[n - 13]), f"Traces P1.{n - 10} inexactes ou incomplètes")
    changements = []
    anciens, refus, refus_acquis, retablis, restants = [], [], [], [], []
    for ident, lecon in b.items():
        source = a[ident]
        verifier(source["chapitre"] == lecon["chapitre"] and
                 len(source["etapes"]) == len(lecon["etapes"]), "Structure modifiée " + ident)
        blocages, admis = [], []
        for i, (old, new) in enumerate(zip(source["etapes"], lecon["etapes"]), 1):
            ligne = dict(new, id=ident, etape=i)
            if (ident, i) == ("fo4", 4):
                verifier(old["commande"] == "doom" and old["classe"] == p14.REFUS
                         and new["commande"] == "forge apercu", "Remplacement fo4.3 incorrect")
                changements.append(dict(ligne, avant=old["commande"]))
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
    verifier(p14.mesures(anciens) == ref17["refusRestants"], "Refus P1.7 incohérents")
    joues = [e for e in retablis if e["id"] in CIBLES]
    verifier(len(changements) == 1 and len(retablis) == len(joues), "Admission imprévue hors Forge")
    verifier([sum(e["id"] == ident for e in joues) for ident in CIBLES] == [3, 7, 9, 5]
             and not any(e["id"] in CIBLES for e in refus_acquis),
             "24 étapes Forge attendues sans refus résiduel")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P18")) == traces_p18(joues),
             "Traces P1.8 inexactes ou incomplètes")
    filtres = {}
    for cle, nom in p14.FILTRES.items():
        lignes = [x for x in retablis if x["classe"] == cle]
        filtres[nom] = dict(p14.mesures(lignes), detail=p14.regrouper(lignes))
    return dict(avant=avant["revision"], apres=apres["revision"], profils=profils, acquis=acquis,
                nouveaux=[x for x in acquis if x not in base], joues=p14.mesures(joues),
                tracesP13=ref13["joues"], tracesP14=ref14["joues"], tracesP15=ref15["joues"],
                tracesP16=ref16["joues"], tracesP17=ref17["joues"], horsParcours=[],
                gardeFo4=dict(index=3, commande="doom", remplacement="forge apercu",
                              resultatAttendu="refus partout", executionVerifiee=False),
                refusAcquis=refus_acquis, refusRestantsAvant=p14.mesures(anciens),
                refusRestants=p14.mesures(refus), retablis=p14.mesures(retablis),
                parFiltre=filtres, etapesRetablies=retablis, reculs=[], modelesModifies=changements,
                priorites=p14.regrouper(refus), portesReference=couverture["portes"],
                referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def rapport(d):
    return (p14.rapport(d)
            .replace("Bilan Android P1.4", "Bilan Android P1.8")
            .replace("nouvelles depuis P1.3", "nouvelles depuis P1.7")
            .replace("étapes de P1.3 sont", f"étapes de P1.3, les {d['tracesP14']['etapes']} "
                     f"de P1.4, les {d['tracesP15']['etapes']} de P1.5, les "
                     f"{d['tracesP16']['etapes']} de P1.6 et les {d['tracesP17']['etapes']} de P1.7 sont")
            .replace("du gain P1.4.", "du gain P1.8.")
            + "\nLa transition de fo4.3 (index depuis zéro) compte pour une des 24 étapes. "
              "Le parcours vérifie `forge apercu`. Le refus de `doom` est vérifié "
              "par les deux parcours JVM.\n")


def temoins(avant, couverture, ref13, ref14, ref15, ref16, ref17, journal):
    apres = deepcopy(avant)
    idx = p14.indexer(apres)
    idx["fo4"]["etapes"][3]["commande"] = "forge apercu"
    lignes = []
    for ident in CIBLES:
        for i, e in enumerate(idx[ident]["etapes"], 1):
            if e["classe"] == p14.REFUS:
                e["classe"] = "locale"
                lignes.append(dict(e, id=ident, etape=i))
    texte = "\n".join([l + ", " + ", ".join(CIBLES) if l.startswith("OK parcours : ") else l
                       for l in journal.splitlines()] + traces_p18(lignes))

    def essai(log):
        return bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, log)

    d = essai(texte)
    verifier(d["joues"]["etapes"] == 24 and d["refusRestants"]["etapes"] == 413
             and "80/165" in rapport(d) and len(d["modelesModifies"]) == 1, "Comptage incorrect")
    mutations = [("fo4", 3, "commande", "doom"), ("fo4", 3, "commande", "apercu"),
                 ("fo4", 3, "classe", p14.REFUS), ("fo7", 2, "commande", "autre"),
                 ("fo6", 5, "classe", p14.REFUS), ("fo5", 2, "classe", p14.REFUS),
                 ("cit10", 1, "classe", "locale")]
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
    trace = "OK P18 fr fo4.0 forge serpent"
    cas = [texte.replace(trace, x) for x in ("", trace + " ", trace.replace(".0 ", ".2 "),
                                             trace.replace(" fr ", " en "), trace + "\n" + trace)]
    cas += [texte.replace(prefixe, "", 1) for prefixe in ("OK modèle fr ", "OK P14 en ", "OK P15 fr ", "OK P16 en ", "OK P17 fr ")]
    cas.append(texte + "\nOK P18 en fo4.1 cat serpent.py")
    cas.append(texte.replace("OK P18 en fo4.3 forge apercu", "OK P18 en fo4.3 doom"))
    for faux in cas:
        try:
            essai(faux)
        except ValueError as err:
            verifier("Traces" in str(err), str(err))
        else:
            raise ValueError("Trace invalide acceptée")
    print("P1.7 vérifié, 1 témoin positif et", len(cas) + len(mutations), "négatifs en mémoire.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in range(12, 19):
        parser.add_argument(f"--p{n}", type=Path, default=p14.RACINE / f"p{n}")
    parser.add_argument("--test-p17", action="store_true")
    args = parser.parse_args()
    cible = args.p17 if args.test_p17 else args.p18
    historiques = {f"bilanP{n}": getattr(args, f"p{n}") / "bilan.json" for n in range(13, 18)}
    sources = dict(avant=args.p17 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", parcours=cible / "parcours-final.log",
                   **historiques)
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    a, b, c = (json.loads(fichiers[k]) for k in ("avant", "apres", "couverture"))
    refs = [json.loads(fichiers[k]) for k in historiques]
    for k in ("avant", "couverture", *list(historiques)[:-1]):
        verifier(sha[k] == refs[-1]["sha256"]["apres" if k == "avant" else k], "Source incohérente " + k)
    journal = fichiers["parcours"].decode()
    if args.test_p17:
        verifier(sha["parcours"] == refs[-1]["sha256"]["parcours"], "Journal P1.7 incohérent")
        temoins(a, c, *refs, journal)
        return
    verifier(cible.resolve() not in {getattr(args, f"p{n}").resolve() for n in range(12, 18)},
             "Cible historique")
    d = bilan(a, b, c, *refs, journal)
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK refus fo4 ")) ==
             ["OK refus fo4 en doom", "OK refus fo4 fr doom"], "Refus de l’ancien modèle absent")
    d["gardeFo4"]["executionVerifiee"] = True
    d["sha256"] = sha
    md = rapport(d)
    (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("P1.8", len(d["acquis"]), "acquis, étapes jouées", d["joues"], "refus", d["refusRestants"])


if __name__ == "__main__":
    main()

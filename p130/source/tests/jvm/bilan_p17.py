"""Bilan Android P1.7. --test-p16 rejoue les témoins en mémoire sans écrire."""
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

CIBLES = ["cit6", "cit7", "cit8", "cit9", "fo0", "fo1", "fo2", "fo3"]
verifier = p14.verifier


def traces_p17(etapes):
    return sorted(f"OK P17 {langue} {e['id']}.{e['etape']-1} {e['commande']}"
                  for langue in ("fr", "en") for e in etapes)


def bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, journal):
    a, b = p14.indexer(avant), p14.indexer(apres)
    acquis, profils = p14.lire_parcours(journal)
    base = ref16["acquis"]
    verifier(ref16["avant"] == ref15["apres"] and ref16["apres"] == avant["revision"] and ref15["avant"] == ref14["apres"]
             and ref14["avant"] == ref13["apres"], "Révisions historiques incohérentes")
    verifier(len(base) == len(set(base)) == 68 and not set(CIBLES).intersection(base)
             and acquis == base + CIBLES, "68 acquis et huit leçons Citadelle et Forge requis")
    infos = {x["id"]: x for x in couverture["lecons"]}
    verifier(a.keys() == b.keys() == set(infos) | set(couverture["validationsP1"]),
             "Catalogue différent de la couverture P1")
    historiques = []
    for ref in (ref13, ref14, ref15, ref16):
        valides = [e for e in ref["etapesRetablies"] if e["id"] in ref["acquis"]]
        verifier(p14.mesures(valides) == ref["joues"], "Référence historique incomplète")
        historiques.append(valides)
    p14.verifier_traces(journal, historiques[0], historiques[1])
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P15")) ==
             p15.traces_p15(historiques[2]), "Traces P1.5 inexactes ou incomplètes")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P16")) ==
             p16.traces_p16(historiques[3]), "Traces P1.6 inexactes ou incomplètes")
    anciens, refus, refus_acquis, retablis, restants = [], [], [], [], []
    for ident, lecon in b.items():
        source = a[ident]
        verifier(source["chapitre"] == lecon["chapitre"] and
                 len(source["etapes"]) == len(lecon["etapes"]), "Structure modifiée " + ident)
        blocages, admis = [], []
        for i, (old, new) in enumerate(zip(source["etapes"], lecon["etapes"]), 1):
            ligne = dict(new, id=ident, etape=i)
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
    verifier(p14.mesures(anciens) == ref16["refusRestants"], "Refus P1.6 incohérents")
    joues = [e for e in retablis if e["id"] in CIBLES]
    verifier([sum(e["id"] == ident for e in joues) for ident in CIBLES] == [2, 3, 3, 4, 0, 5, 8, 9]
             and not any(e["id"] in CIBLES for e in refus_acquis),
             "34 étapes Citadelle et Forge attendues sans refus résiduel")
    modeles = {e["commande"] for e in joues}
    possibles = [e for e in anciens if e["id"] not in CIBLES and e["commande"] in modeles]
    hors = [e for e in retablis if e["id"] not in CIBLES]
    autorises = {(e["id"], e["etape"]) for e in possibles}
    verifier(all((e["id"], e["etape"]) in autorises for e in hors), "Admission imprévue hors parcours")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P17")) == traces_p17(joues),
             "Traces P1.7 inexactes ou incomplètes")
    filtres = {}
    for cle, nom in p14.FILTRES.items():
        lignes = [x for x in retablis if x["classe"] == cle]
        filtres[nom] = dict(p14.mesures(lignes), detail=p14.regrouper(lignes))
    return dict(avant=avant["revision"], apres=apres["revision"], profils=profils, acquis=acquis,
                nouveaux=[x for x in acquis if x not in base], joues=p14.mesures(joues),
                tracesP13=ref13["joues"], tracesP14=ref14["joues"], tracesP15=ref15["joues"],
                tracesP16=ref16["joues"], horsParcours=hors, chevauchementsPossibles=possibles,
                gardeFo4=dict(index=3, commande="doom", admisParFiltre=False,
                              resultatAttendu="refus partout", executionVerifiee=False),
                refusAcquis=refus_acquis, refusRestantsAvant=p14.mesures(anciens),
                refusRestants=p14.mesures(refus), retablis=p14.mesures(retablis),
                parFiltre=filtres, etapesRetablies=retablis, reculs=[], modelesModifies=[],
                priorites=p14.regrouper(refus), portesReference=couverture["portes"],
                referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def rapport(d):
    possibles = ", ".join(f"{e['id']}.{e['etape']-1} {p14.code(e['commande'])}"
                          for e in d["chevauchementsPossibles"])
    return (p14.rapport(d)
            .replace("Autres occurrences admises", "Modèles identiques hors parcours (indices depuis zéro) · "
                     + (possibles or "aucun") + "\n\nAutres occurrences admises")
            .replace("Bilan Android P1.4", "Bilan Android P1.7")
            .replace("nouvelles depuis P1.3", "nouvelles depuis P1.6")
            .replace("étapes de P1.3 sont", f"étapes de P1.3, les {d['tracesP14']['etapes']} "
                     f"de P1.4, les {d['tracesP15']['etapes']} de P1.5 et les "
                     f"{d['tracesP16']['etapes']} de P1.6 sont")
            .replace("du gain P1.4.", "du gain P1.7."))


def temoins(avant, couverture, ref13, ref14, ref15, ref16, journal):
    apres = deepcopy(avant)
    idx = p14.indexer(apres)
    lignes = []
    for ident in CIBLES:
        for i, e in enumerate(idx[ident]["etapes"], 1):
            if e["classe"] == p14.REFUS:
                e["classe"] = "locale"
                lignes.append(dict(e, id=ident, etape=i))
    texte = "\n".join([l + ", " + ", ".join(CIBLES) if l.startswith("OK parcours : ") else l
                       for l in journal.splitlines()] + traces_p17(lignes))

    def essai(log):
        return bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, log)

    d = essai(texte)
    verifier(d["joues"]["etapes"] == 34 and d["refusRestants"]["etapes"] == 439
             and "76/165" in rapport(d), "Comptage incorrect")
    chevauchements = [(e["id"], e["etape"] - 1) for e in d["chevauchementsPossibles"]]
    verifier(sorted(chevauchements) == [("cit16", 2), ("ct7", 2)], "Chevauchements incorrects")
    for ident, i in chevauchements:
        idx[ident]["etapes"][i]["classe"] = "locale"
    avec = essai(texte)
    verifier(avec["joues"] == d["joues"] and len(avec["horsParcours"]) == 2
             and avec["refusRestants"]["etapes"] == 437, "Double comptage")
    for ident, i in chevauchements:
        idx[ident]["etapes"][i]["classe"] = p14.REFUS
    mutations = [("cit6", 1, "commande", "autre"), ("fo0", 1, "classe", p14.REFUS),
                 ("fo4", 3, "classe", "locale"), ("cit7", 1, "classe", p14.REFUS),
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
    trace = "OK P17 fr cit6.1 grep rm cadeau.sh"
    cas = [texte.replace(trace, x) for x in ("", trace + " ", trace.replace(".1 ", ".2 "),
                                             trace.replace(" fr ", " en "), trace + "\n" + trace)]
    cas += [texte.replace(prefixe, "", 1) for prefixe in ("OK modèle fr ", "OK P14 en ", "OK P15 fr ", "OK P16 en ")]
    cas.append(texte + "\nOK P17 en ct7.2 kill ?")
    for faux in cas:
        try:
            essai(faux)
        except ValueError as err:
            verifier("Traces" in str(err), str(err))
        else:
            raise ValueError("Trace invalide acceptée")
    print("P1.6 vérifié, 2 témoins positifs et", len(cas) + len(mutations), "négatifs en mémoire.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for nom in ("p12", "p13", "p14", "p15", "p16", "p17"):
        parser.add_argument("--" + nom, type=Path, default=p14.RACINE / nom)
    parser.add_argument("--test-p16", action="store_true")
    args = parser.parse_args()
    cible = args.p16 if args.test_p16 else args.p17
    sources = dict(avant=args.p16 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", bilanP13=args.p13 / "bilan.json",
                   bilanP14=args.p14 / "bilan.json", bilanP15=args.p15 / "bilan.json",
                   bilanP16=args.p16 / "bilan.json", parcours=cible / "parcours-final.log")
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    a, b, c, r13, r14, r15, r16 = (json.loads(fichiers[k]) for k in
                              ("avant", "apres", "couverture", "bilanP13", "bilanP14", "bilanP15", "bilanP16"))
    for k in ("avant", "couverture", "bilanP13", "bilanP14", "bilanP15"):
        verifier(sha[k] == r16["sha256"]["apres" if k == "avant" else k], "Source incohérente " + k)
    journal = fichiers["parcours"].decode()
    if args.test_p16:
        verifier(sha["parcours"] == r16["sha256"]["parcours"], "Journal P1.6 incohérent")
        temoins(a, c, r13, r14, r15, r16, journal)
        return
    verifier(cible.resolve() not in {p.resolve() for p in (args.p12, args.p13, args.p14, args.p15, args.p16)},
             "Cible historique")
    d = bilan(a, b, c, r13, r14, r15, r16, journal)
    d["sha256"] = sha
    md = rapport(d)
    (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("P1.7", len(d["acquis"]), "acquis, étapes jouées", d["joues"], "refus", d["refusRestants"])


if __name__ == "__main__":
    main()

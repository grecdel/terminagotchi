"""Bilan Android P1.26. --test-p125 rejoue les témoins en mémoire sans écrire."""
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

BASE = "815bcd4169966aba000c8f7f8b7268e9aa5fd6ae"
ACTIONS = {
    "cr2": ("crypte avance", "crypte recule", "crypte demi", "crypte fresque", "crypte etoiles ?"),
    "cr3": ("crypte empreinte 1", "crypte empreinte 2", "crypte compare", "crypte sceau ?"),
}
CIBLES = list(ACTIONS)
verifier = p14.verifier


def traces_p126(etapes):
    return sorted(f"OK P126 {langue} {e['id']}.{e['etape']-1} {e['commande']}"
                  for langue in ("fr", "en") for e in etapes)


def bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125, journal):
    a, b = p14.indexer(avant), p14.indexer(apres)
    acquis, profils = p14.lire_parcours(journal)
    base = ref125["acquis"]
    refs = (ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125)
    verifier(ref125["apres"] == avant["revision"] and
             all(x["apres"] == y["avant"] for x, y in zip(refs, refs[1:])),
             "Révisions historiques incohérentes")
    verifier(len(base) == len(set(base)) == 152 and not set(CIBLES).intersection(base)
             and base[-1] == "cit16" and acquis == base + CIBLES, "152 acquis puis cr2 et cr3 requis")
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
                   p113.traces_p113, p114.traces_p114, p115.traces_p115, p116.traces_p116, p117.traces_p117, p118.traces_p118, p119.traces_p119, p120.traces_p120, p121.traces_p121, p122.traces_p122, p123.traces_p123, p124.traces_p124, p125.traces_p125)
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
                         and old["classe"] == p14.REFUS and old["commande"] != new["commande"]
                         and new["commande"] == ACTIONS[ident][i-1]
                         and new["classe"] == "locale" and new["reseauFacultatif"] is False
                         and new["echecAttendu"] is False, f"Adaptation incorrecte {ident}.{i-1}")
                joues.append(ligne)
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
    verifier(len(joues) == 9 and len(refus) == ref125["refusRestants"]["etapes"] - 9,
             "Neuf adaptations attendues")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P126")) == traces_p126(joues),
             "Traces P1.26 inexactes ou incomplètes")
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
                tracesP124=ref124["joues"], tracesP125=ref125["joues"], horsParcours=[],
                gardeFo4=dict(index=3, commande="doom", remplacement="forge apercu",
                              resultatAttendu="refus partout", executionVerifiee=True),
                refusAcquis=refus_acquis, refusRestantsAvant=ref125["refusRestants"],
                refusRestants=p14.mesures(refus), retablis=p14.mesures([]), etapesRetablies=[],
                adaptations=p14.mesures(joues), etapesAdaptees=joues, originauxAdmis=0,
                reclassements=[], parFiltre=filtres, reculs=[],
                modelesModifies=[dict(id=e["id"], etape=e["etape"], commande=e["commande"],
                                      type="adaptation narrative") for e in joues],
                portesReference=couverture["portes"],
                referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def rapport(d):
    lignes = [
        "# Termina · Bilan Android P1.26", "",
        f"Base de code `{d['baseCode']}`. Inventaires `{d['avant']}` → `{d['apres']}`.", "",
        f"Les parcours JVM français et anglais couvrent **{len(d['acquis'])}/165 leçons**, "
        "dont deux nouvelles depuis P1.25.", "",
        "Nouveaux acquis · cr2, cr3", "",
        "Neuf adaptations narratives locales ont été jouées dans les deux langues. "
        "Aucun modèle original n’a été ouvert ou exécuté par ce bilan. "
        "Les neuf modèles remplacés restent exclus du décompte des modèles rétablis. "
        "Chaque action exige un succès, y compris le choix du sceau en cr3.3.", "",
        "Les traces de P1.3 à P1.25 sont contrôlées séparément et exclues du gain.", "",
        f"Les refus hors acquis passent de {d['refusRestantsAvant']['etapes']} à "
        f"{d['refusRestants']['etapes']}. Il reste {len(d['restants'])} leçons.", "",
        "## Leçons restantes", "", "| ID | Titre FR | Refus |", "|---|---|---:|"]
    for lecon in d["restants"]:
        titre = lecon["titre"].replace("|", "&#124;")
        lignes.append(f"| {lecon['id']} | {titre} | {lecon['refus']} |")
    lignes += ["", "Ce bilan compare des traces de simulations fictives. Il n’exécute aucun modèle "
               "et ne vérifie pas le rendu Android.", ""]
    return "\n".join(lignes)


def temoins(avant, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125, journal):
    apres = deepcopy(avant)
    idx = p14.indexer(apres)
    lignes = []
    for ident in CIBLES:
        for i, e in enumerate(idx[ident]["etapes"], 1):
            if e["classe"] == p14.REFUS:
                e.update(classe="locale", commande=ACTIONS[ident][i-1], echecAttendu=False)
                lignes.append(dict(e, id=ident, etape=i))
    texte = "\n".join([l + ", " + ", ".join(CIBLES) if l.startswith("OK parcours : ") else l
                       for l in journal.splitlines()] + traces_p126(lignes))

    def essai(log):
        return bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, ref120, ref121, ref122, ref123, ref124, ref125, log)

    d = essai(texte)
    md = rapport(d)
    verifier("dont deux nouvelles depuis P1.25" in md and "Nouveaux acquis · cr2, cr3" in md
             and "Neuf adaptations narratives" in md, "Accord incorrect")
    verifier(d["joues"] == d["adaptations"] == dict(etapes=9, modeles=9, commandes=1, lecons=2)
             and d["refusRestants"]["etapes"] == sum(x["refus"] for x in d["restants"]) == 41
             and len(d["restants"]) == 11 and "154/165" in md
             and d["nouveaux"] == CIBLES and len(d["modelesModifies"]) == 9
             and not d["etapesRetablies"] and not d["originauxAdmis"], "Comptage incorrect")
    try:
        essai(texte.replace(", cr2, cr3", ", cr3, cr2"))
    except ValueError as err:
        verifier("152 acquis" in str(err), str(err))
    else:
        raise ValueError("Ordre inversé accepté")
    mutations = [(ident, i, "commande", "autre") for ident in CIBLES for i in range(len(ACTIONS[ident]))]
    mutations += [("cr3", 3, "echecAttendu", True), ("cr2", 0, "classe", p14.REFUS),
                  ("cr3", 0, "classe", "exercice"), ("cr2", 1, "reseauFacultatif", True),
                  ("cit16", 0, "commande", "autre"), ("cit16", 2, "classe", "exercice")]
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
    trace = "OK P126 fr cr2.0 crypte avance"
    cas = [texte.replace(trace, x) for x in ("", trace + " ", trace.replace(".0 ", ".1 "),
                                              trace.replace(" fr ", " en "), trace + "\n" + trace)]
    cas += [texte.replace(prefixe, "", 1) for prefixe in
            ("OK modèle fr ", "OK P14 en ", "OK P15 fr ", "OK P16 en ", "OK P17 fr ", "OK P18 en ", "OK P19 fr ", "OK P110 en ", "OK P111 fr ", "OK P112 en ", "OK P113 fr ", "OK P114 en ", "OK P115 fr ", "OK P116 en ", "OK P117 fr ", "OK P118 en ", "OK P119 fr ", "OK P120 en ", "OK P121 fr ", "OK P122 en ", "OK P123 fr ", "OK P124 en ", "OK P125 fr ")]
    cas.append(texte.replace("OK P126 en cr3.3 crypte sceau ?", ""))
    cas.append(texte.replace("OK P126 fr cr2.4 crypte etoiles ?", "OK P126 fr cr2.4 crypte etoiles"))
    cas.append(texte.replace("OK refus fo4 en doom", ""))
    for faux in cas:
        try:
            essai(faux)
        except ValueError as err:
            verifier("Traces" in str(err), str(err))
        else:
            raise ValueError("Trace invalide acceptée")
    print("P1.25 vérifié, 1 témoin positif et", len(cas) + len(mutations) + 1, "négatifs en mémoire.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in (*range(12, 20), *range(110, 127)):
        parser.add_argument(f"--p{n}", type=Path, default=p14.RACINE / f"p{n}")
    parser.add_argument("--test-p125", action="store_true")
    args = parser.parse_args()
    cible = args.p125 if args.test_p125 else args.p126
    historiques = {f"bilanP{n}": getattr(args, f"p{n}") / "bilan.json" for n in (*range(13, 20), *range(110, 126))}
    sources = dict(avant=args.p125 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", parcours=cible / "parcours-final.log",
                   **historiques)
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    a, b, c = (json.loads(fichiers[k]) for k in ("avant", "apres", "couverture"))
    refs = [json.loads(fichiers[k]) for k in historiques]
    for k in ("avant", "couverture", *list(historiques)[:-1]):
        verifier(sha[k] == refs[-1]["sha256"]["apres" if k == "avant" else k], "Source incohérente " + k)
    journal = fichiers["parcours"].decode()
    if args.test_p125:
        verifier(sha["parcours"] == refs[-1]["sha256"]["parcours"], "Journal P1.25 incohérent")
        temoins(a, c, *refs, journal)
        return
    verifier(cible.resolve() not in {getattr(args, f"p{n}").resolve() for n in (*range(12, 20), *range(110, 126))},
             "Cible historique")
    d = bilan(a, b, c, *refs, journal)
    d["sha256"] = sha
    md = rapport(d)
    (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("P1.26", len(d["acquis"]), "acquis, étapes jouées", d["joues"], "refus", d["refusRestants"])


if __name__ == "__main__":
    main()

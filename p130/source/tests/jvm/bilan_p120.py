"""Bilan Android P1.20. --test-p119 rejoue les témoins en mémoire sans écrire."""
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

BASE = "ca791142bed9896f129be63c6294505a5fd8510e"
CIBLES = ["tour0", "tour1", "telephone0", "telephone1", "telephone2"]
verifier = p14.verifier


def traces_p120(etapes):
    return sorted(f"OK P120 {langue} {e['id']}.{e['etape']-1} {e['commande']}"
                  for langue in ("fr", "en") for e in etapes)


def bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, journal):
    a, b = p14.indexer(avant), p14.indexer(apres)
    acquis, profils = p14.lire_parcours(journal)
    base = ref119["acquis"]
    refs = (ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119)
    verifier(ref119["apres"] == avant["revision"] and
             all(x["apres"] == y["avant"] for x, y in zip(refs, refs[1:])),
             "Révisions historiques incohérentes")
    verifier(len(base) == len(set(base)) == 138 and not set(CIBLES).intersection(base)
             and acquis == base + CIBLES, "138 acquis et cinq leçons Tour et Téléphone requis")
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
                   p113.traces_p113, p114.traces_p114, p115.traces_p115, p116.traces_p116, p117.traces_p117, p118.traces_p118, p119.traces_p119)
    for n, generer in enumerate(generateurs, 5):
        verifier(sorted(l for l in journal.splitlines() if l.startswith(f"OK P1{n}")) ==
                 generer(historiques[n - 3]), f"Traces P1.{n} inexactes ou incomplètes")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK refus fo4 ")) ==
             ["OK refus fo4 en doom", "OK refus fo4 fr doom"], "Traces de refus fo4 absentes")
    changements, reseau = [], []
    reclassements = []
    anciens, refus, refus_acquis, retablis, restants = [], [], [], [], []
    for ident, lecon in b.items():
        source = a[ident]
        verifier(source["chapitre"] == lecon["chapitre"] and
                 len(source["etapes"]) == len(lecon["etapes"]), "Structure modifiée " + ident)
        blocages, admis = [], []
        for i, (old, new) in enumerate(zip(source["etapes"], lecon["etapes"]), 1):
            ligne = dict(new, id=ident, etape=i)
            if (ident, i) == ("telephone2", 3):
                verifier(old["commande"].startswith("sms ") and old["commande"].split()[1].isdigit()
                         and new["commande"] == "sms Pixou coucou", "Destinataire fictif attendu")
                changements.append(dict(ligne, avant="sms [numéro masqué] coucou"))
            else:
                verifier(old["commande"] == new["commande"], f"Modèle modifié {ident}.{i-1}")
            if ident in CIBLES:
                verifier(new["reseauFacultatif"] is False, f"Réseau facultatif en {ident}.{i-1}")
                if old["reseauFacultatif"]:
                    reseau.append(f"{ident}.{i-1}")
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
    verifier(p14.mesures(anciens) == ref119["refusRestants"], "Refus P1.19 incohérents")
    verifier(len(changements) == 1 and reseau == ["tour0.1", "tour0.2"], "Transitions inattendues")
    verifier(not reclassements, "Reclassement inattendu")
    verifier(all(e["classe"] == "locale" for e in retablis), "Commande rétablie hors Commandes.locale")
    joues = [e for e in retablis if e["id"] in CIBLES]
    verifier(len(retablis) == len(joues), "Admission imprévue hors Tour et Téléphone")
    verifier([sum(e["id"] == ident for e in joues) for ident in CIBLES] == [1, 1, 4, 4, 3]
             and not any(e["id"] in CIBLES for e in refus_acquis),
             "13 étapes Tour et Téléphone attendues sans refus résiduel")
    verifier(sorted(l for l in journal.splitlines() if l.startswith("OK P120")) == traces_p120(joues),
             "Traces P1.20 inexactes ou incomplètes")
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
                tracesP118=ref118["joues"], tracesP119=ref119["joues"], horsParcours=[],
                gardeFo4=dict(index=3, commande="doom", remplacement="forge apercu",
                              resultatAttendu="refus partout", executionVerifiee=True),
                refusAcquis=refus_acquis, refusRestantsAvant=p14.mesures(anciens),
                refusRestants=p14.mesures(refus), retablis=p14.mesures(retablis),
                reclassements=reclassements,
                parFiltre=filtres, etapesRetablies=retablis, reculs=[], modelesModifies=changements,
                reseauFacultatifRetire=reseau,
                priorites=p14.regrouper(refus), portesReference=couverture["portes"],
                referencePortes=couverture["reference"],
                sansRefus=[x["id"] for x in restants if not x["refus"]], restants=restants)


def rapport(d):
    historiques = [f"{d[f'tracesP1{n}']['etapes']} de P1.{n}" for n in range(4, 20)]
    return (p14.rapport(d)
            .replace("Bilan Android P1.4", "Bilan Android P1.20")
            .replace("nouvelles depuis P1.3", "nouvelles depuis P1.19")
            .replace("étapes de P1.3 sont", "étapes de P1.3, les " + ", les ".join(historiques[:-1])
                     + " et les " + historiques[-1] + " sont")
            .replace("du gain P1.4.", "du gain P1.20.")
            + f"\nBase de code `{d['baseCode']}`. Chaque étape auparavant refusée produit une seule trace "
              "par langue. Les treize étapes de la Tour et du Téléphone passent par Commandes.locale. "
              "Le destinataire du SMS simulé est Pixou. Les étapes tour0.1 et tour0.2 exigent "
              "désormais un succès sans dérogation réseau. Seule tour0.1 était refusée.\n")


def temoins(avant, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, journal):
    apres = deepcopy(avant)
    idx = p14.indexer(apres)
    historique = idx["telephone2"]["etapes"][2]["commande"]
    idx["telephone2"]["etapes"][2]["commande"] = "sms Pixou coucou"
    for i in (1, 2):
        idx["tour0"]["etapes"][i]["reseauFacultatif"] = False
    lignes = []
    for ident in CIBLES:
        for i, e in enumerate(idx[ident]["etapes"], 1):
            if e["classe"] == p14.REFUS:
                e["classe"] = "locale"
                lignes.append(dict(e, id=ident, etape=i))
    texte = "\n".join([l + ", " + ", ".join(CIBLES) if l.startswith("OK parcours : ") else l
                       for l in journal.splitlines()] + traces_p120(lignes))

    def essai(log):
        return bilan(avant, apres, couverture, ref13, ref14, ref15, ref16, ref17, ref18, ref19, ref110, ref111, ref112, ref113, ref114, ref115, ref116, ref117, ref118, ref119, log)

    d = essai(texte)
    md = rapport(d)
    verifier("dont 5 nouvelles depuis P1.19" in md and "Nouveaux acquis · " + ", ".join(CIBLES) in md
             and "13 étapes dans 5 leçons" in md, "Accord au pluriel incorrect")
    verifier(d["joues"] == dict(etapes=13, modeles=13, commandes=11, lecons=5)
             and d["refusRestants"]["etapes"] == 80 and "143/165" in md
             and d["nouveaux"] == CIBLES and len(d["modelesModifies"]) == 1 and not d["reclassements"],
             "Comptage incorrect")
    try:
        essai(texte.replace(", telephone2", ""))
    except ValueError as err:
        verifier("138 acquis" in str(err), str(err))
    else:
        raise ValueError("Parcours sans telephone2 accepté")
    verifier(historique.split()[1] not in md + json.dumps(d), "Ancien destinataire exposé")
    mutations = [("telephone2", 2, "commande", historique), ("telephone2", 2, "commande", "sms autre coucou"),
                 ("tour0", 1, "reseauFacultatif", True), ("tour0", 2, "reseauFacultatif", True),
                 ("tour1", 1, "commande", "web"), ("telephone2", 2, "classe", p14.REFUS),
                 ("tour0", 0, "classe", p14.REFUS), ("sm8", 0, "classe", "exercice"),
                 ("tour1", 0, "classe", "locale"), ("telephone1", 1, "classe", "exercice"),
                 ("at7", 4, "commande", "lampe on"), ("cit10", 1, "classe", "locale")]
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
    trace = "OK P120 fr tour0.1 ping -c 3 example.com"
    cas = [texte.replace(trace + "\n", x + "\n", 1)
           for x in ("", trace + " ", trace.replace(".1 ", ".0 "),
                     trace.replace(" fr ", " en "), trace + "\n" + trace)]
    cas += [texte.replace(prefixe, "", 1) for prefixe in
            ("OK modèle fr ", "OK P14 en ", "OK P15 fr ", "OK P16 en ", "OK P17 fr ", "OK P18 en ", "OK P19 fr ", "OK P110 en ", "OK P111 fr ", "OK P112 en ", "OK P113 fr ", "OK P114 en ", "OK P115 fr ", "OK P116 en ", "OK P117 fr ", "OK P118 en ", "OK P119 fr ")]
    cas.append(texte.replace("OK P120 fr telephone2.2 sms Pixou coucou", "OK P120 fr telephone2.2 " + historique))
    cas.append(texte + "\nOK P120 en tour0.2 ifconfig")
    cas.append(texte + "\nOK P120 fr tour1.0 hostname")
    cas.append(texte.replace("OK P120 fr telephone1.2 web wikipedia.org", "OK P120 fr telephone1.2 web example.com"))
    cas.append(texte.replace("OK P120 en telephone0.0 ", "OK P120 en telephone0.1 "))
    cas.append(texte.replace("OK P120 fr telephone2.2 ", "OK P120 fr telephone2.1 "))
    cas.append(texte.replace("OK refus fo4 en doom", ""))
    for faux in cas:
        try:
            essai(faux)
        except ValueError as err:
            verifier("Traces" in str(err), str(err))
        else:
            raise ValueError("Trace invalide acceptée")
    print("P1.19 vérifié, 1 témoin positif et", len(cas) + len(mutations) + 1, "négatifs en mémoire.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in (*range(12, 20), *range(110, 121)):
        parser.add_argument(f"--p{n}", type=Path, default=p14.RACINE / f"p{n}")
    parser.add_argument("--test-p119", action="store_true")
    args = parser.parse_args()
    cible = args.p119 if args.test_p119 else args.p120
    historiques = {f"bilanP{n}": getattr(args, f"p{n}") / "bilan.json" for n in (*range(13, 20), *range(110, 120))}
    sources = dict(avant=args.p119 / "inventaire-apres.json", apres=cible / "inventaire-apres.json",
                   couverture=args.p12 / "couverture.json", parcours=cible / "parcours-final.log",
                   **historiques)
    fichiers = {k: p.read_bytes() for k, p in sources.items()}
    sha = {k: hashlib.sha256(v).hexdigest() for k, v in fichiers.items()}
    a, b, c = (json.loads(fichiers[k]) for k in ("avant", "apres", "couverture"))
    refs = [json.loads(fichiers[k]) for k in historiques]
    for k in ("avant", "couverture", *list(historiques)[:-1]):
        verifier(sha[k] == refs[-1]["sha256"]["apres" if k == "avant" else k], "Source incohérente " + k)
    journal = fichiers["parcours"].decode()
    if args.test_p119:
        verifier(sha["parcours"] == refs[-1]["sha256"]["parcours"], "Journal P1.19 incohérent")
        temoins(a, c, *refs, journal)
        return
    verifier(cible.resolve() not in {getattr(args, f"p{n}").resolve() for n in (*range(12, 20), *range(110, 120))},
             "Cible historique")
    d = bilan(a, b, c, *refs, journal)
    d["sha256"] = sha
    md = rapport(d)
    (cible / "bilan.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (cible / "bilan.md").write_text(md, encoding="utf-8")
    print("P1.20", len(d["acquis"]), "acquis, étapes jouées", d["joues"], "refus", d["refusRestants"])


if __name__ == "__main__":
    main()

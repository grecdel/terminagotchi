#!/usr/bin/env python3
"""Crée la paire de clés qui signe les mises à jour de Terminagotchi (Ed25519) — AUTRE POSSIBILITÉ.

LE PLUS SIMPLE (rien à installer ni à committer) : créer seulement le secret GitHub, la fabrication fait le reste
(outils/maj/poser_cle_publique.py calcule la clé publique et l'écrit dans le jeu avant de compiler) :
  1. ouvrir un terminal (sur Fedora : touche Super, taper « Terminal », Entrée) ;
  2. taper : openssl rand -base64 32   puis Entrée ; une ligne de 44 caractères s'affiche (elle finit par « = ») ;
  3. la copier (sélectionner, puis Ctrl+Maj+C) ;
  4. sur GitHub : dépôt terminagotchi › Settings › Secrets and variables › Actions › New repository secret ;
     Name : TGT_UPDATE_KEY · Secret : coller la ligne · Add secret ;
  5. fermer le terminal (la ligne ne doit rester nulle part ailleurs que dans le secret).

Ce script-ci fait la même chose autrement (il faut le dépôt cloné) :

    python3 outils/maj/creer_cle.py

  - la clé PRIVÉE est affichée une seule fois à l'écran : on la colle dans un secret GitHub nommé TGT_UPDATE_KEY
    (dépôt › Settings › Secrets and variables › Actions › New repository secret). Elle n'est écrite dans AUCUN fichier ;
  - la clé PUBLIQUE est écrite dans pc/tg/maj_cle.py et app/src/maj/java/fr/terminagotchi/MajCle.kt (à committer) :
    c'est elle que le jeu embarque pour vérifier.

Tant que la clé publique n'est pas dans une version publiée, le jeu n'installe rien tout seul (il montre le lien).
Si une clé existe déjà, le script refuse (--remplacer pour en changer : les jeux déjà installés, qui ont l'ancienne clé
publique, n'accepteront plus les mises à jour automatiques et montreront seulement le lien).
Perdre la clé privée n'est pas grave pour les joueurs : on en refait une, et la mise à jour suivante se fait à la main.
"""
import argparse
import base64
import os
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import signature  # noqa: E402
from tg import maj_signature  # noqa: E402

FICHIERS = ("pc/tg/maj_cle.py", "app/src/maj/java/fr/terminagotchi/MajCle.kt")
MOTIF = re.compile(r'(CLE_PUBLIQUE = ")([^"]*)(")')


def cle_ecrite(racine):
    """Les clés publiques déjà écrites dans les deux fichiers (une liste de 2 textes)."""
    out = []
    for f in FICHIERS:
        m = MOTIF.search((Path(racine) / f).read_text(encoding="utf-8"))
        if not m:
            raise SystemExit(f"✖ {f} : la ligne CLE_PUBLIQUE est introuvable")
        out.append(m.group(2))
    return out


def ecrire(racine, publique):
    for f in FICHIERS:
        p = Path(racine) / f
        p.write_text(MOTIF.sub(lambda m: m.group(1) + publique + m.group(3), p.read_text(encoding="utf-8"), count=1),
                     encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Crée la clé de signature des mises à jour.")
    ap.add_argument("--racine", default=str(ICI.parent.parent), help="dossier du dépôt (pour les tests : un dossier temporaire)")
    ap.add_argument("--remplacer", action="store_true", help="remplacer une clé publique déjà écrite")
    a = ap.parse_args()
    deja = cle_ecrite(a.racine)
    if any(deja) and not a.remplacer:
        raise SystemExit("✖ Une clé publique est déjà écrite dans le dépôt. Rien n'a été changé.\n"
                         "  (--remplacer pour en créer une nouvelle : à ne faire que si la clé privée est perdue ou a fui)")
    graine = os.urandom(32)
    publique = signature.cle_publique(graine)
    essai = b"terminagotchi : essai de la nouvelle cle"
    if not maj_signature.verifier(publique, essai, signature.signer(graine, essai)):
        raise SystemExit("✖ La clé créée ne se vérifie pas elle-même : rien n'a été écrit.")
    pub64 = base64.b64encode(publique).decode("ascii")
    ecrire(a.racine, pub64)
    print("✓ Clé PUBLIQUE écrite (à committer) :")
    for f in FICHIERS:
        print("    " + f)
    print("    " + pub64)
    print()
    print("Clé PRIVÉE — affichée UNE SEULE FOIS, elle n'est écrite nulle part :")
    print()
    print("    " + base64.b64encode(graine).decode("ascii"))
    print()
    print("À faire maintenant :")
    print("  1. GitHub › dépôt terminagotchi › Settings › Secrets and variables › Actions › New repository secret")
    print("     Nom : TGT_UPDATE_KEY      Valeur : la ligne ci-dessus (sans espaces)")
    print("  2. committer les deux fichiers de la clé publique et envoyer sur main")
    print("  3. effacer cet écran (la clé privée ne doit rester que dans le secret GitHub)")


if __name__ == "__main__":
    main()

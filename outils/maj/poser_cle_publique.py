#!/usr/bin/env python3
"""Écrit la clé PUBLIQUE des mises à jour dans le jeu, calculée à partir du secret, juste avant de compiler.

    TGT_UPDATE_KEY=… python3 outils/maj/poser_cle_publique.py          (appelé par .github/workflows/apk.yml)

Le secret GitHub TGT_UPDATE_KEY est la clé PRIVÉE (une « graine » de 32 octets en base64, par exemple la ligne
donnée par `openssl rand -base64 32`). Ce script en déduit la clé publique et l'écrit dans pc/tg/maj_cle.py et
app/src/maj/java/fr/terminagotchi/MajCle.kt, dans la copie de travail de la fabrication seulement (jamais committé).
Ainsi le propriétaire n'a qu'à créer le secret : rien à lancer ni à committer.

  - secret absent ou vide : rien n'est écrit, la clé reste vide (le jeu montre seulement le lien), code de sortie 0 ;
  - secret mal formé (pas 32 octets en base64 une fois les espaces et retours à la ligne retirés) : ÉCHEC, avec un
    message clair, sans jamais afficher la valeur ;
  - une clé publique déjà écrite dans le dépôt (creer_cle.py) qui ne va pas avec le secret : ÉCHEC (les jeux déjà
    installés la refuseraient) ; la même : rien ne change.
La clé publique calculée est affichée (elle est publique) : elle doit rester la même d'une fabrication à l'autre.
"""
import argparse
import base64
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import creer_cle  # noqa: E402
import signature  # noqa: E402

SECRET = "TGT_UPDATE_KEY"


def main():
    ap = argparse.ArgumentParser(description="Écrit la clé publique des mises à jour, calculée depuis le secret.")
    ap.add_argument("--racine", default=str(ICI.parent.parent), help="dossier du dépôt (pour les tests : un dossier temporaire)")
    a = ap.parse_args()
    texte = os.environ.get(SECRET, "")
    if not texte.strip():
        print(f"pas de secret {SECRET} : clé publique laissée vide (les jeux montreront seulement le lien).")
        return 0
    graine = signature.graine_du_texte(texte)
    if graine is None:
        print(f"✖ le secret {SECRET} est mal formé : il faut 32 octets en base64, par exemple la ligne affichée par\n"
              "  `openssl rand -base64 32`. Refaire le secret sur GitHub (Settings › Secrets and variables › Actions).",
              file=sys.stderr)
        return 1
    publique = base64.b64encode(signature.cle_publique(graine)).decode("ascii")
    deja = [k for k in creer_cle.cle_ecrite(a.racine) if k]
    if any(k != publique for k in deja):
        print(f"✖ la clé publique déjà écrite dans le dépôt ne va pas avec le secret {SECRET} : rien n'a été changé.\n"
              "  (vider CLE_PUBLIQUE dans pc/tg/maj_cle.py et MajCle.kt, ou remettre l'ancien secret)", file=sys.stderr)
        return 1
    creer_cle.ecrire(a.racine, publique)
    if creer_cle.cle_ecrite(a.racine) != [publique, publique]:
        print("✖ la clé publique n'a pas pu être écrite dans les deux fichiers.", file=sys.stderr)
        return 1
    print(f"✓ clé publique des mises à jour (elle doit rester la même d'une fabrication à l'autre) : {publique}")
    for f in creer_cle.FICHIERS:
        print("    écrite dans " + f)
    return 0


if __name__ == "__main__":
    sys.exit(main())

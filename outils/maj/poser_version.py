#!/usr/bin/env python3
"""Écrit la version dans le jeu PC juste avant de fabriquer le .pyz (appelé par la fabrication, jamais committé).

    python3 outils/maj/poser_version.py 0.1.123            (canal « stable »)

Le jeu lit pc/tg/maj_version.py pour savoir quelle version il est : sans cela (code source, version d'essai), il ne
propose pas de mise à jour intégrée.
"""
import re
import sys
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent.parent / "pc" / "tg" / "maj_version.py"


def main():
    if len(sys.argv) < 2 or not re.fullmatch(r"[0-9]{1,6}(\.[0-9]{1,9}){1,3}", sys.argv[1]):
        raise SystemExit("usage : poser_version.py 0.1.123 [canal]")
    canal = sys.argv[2] if len(sys.argv) > 2 else "stable"
    if not re.fullmatch(r"[a-z]{1,20}", canal):
        raise SystemExit("canal : des lettres minuscules seulement")
    texte = FICHIER.read_text(encoding="utf-8")
    texte = re.sub(r'^VERSION = "[^"]*"', f'VERSION = "{sys.argv[1]}"', texte, count=1, flags=re.M)
    texte = re.sub(r'^CANAL = "[^"]*"', f'CANAL = "{canal}"', texte, count=1, flags=re.M)
    FICHIER.write_text(texte, encoding="utf-8")
    print(f"version du jeu PC : {sys.argv[1]} ({canal})")


if __name__ == "__main__":
    main()

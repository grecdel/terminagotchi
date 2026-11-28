#!/usr/bin/env python3
"""Fabrique le manifeste des mises à jour (maj.json) et, si la clé est là, sa signature (maj.json.sig).

    python3 outils/maj/signer.py --version 0.1.123 --sortie dist terminagotchi.apk terminagotchi.pyz terminagotchi-installeur.exe

maj.json : la version et, pour chaque fichier publié, son nom, sa taille et son empreinte SHA-256.
maj.json.sig : la signature Ed25519 (base64) des octets exacts de maj.json, faite avec la clé privée lue dans la variable
d'environnement TGT_UPDATE_KEY (le secret GitHub du même nom ; jamais affichée, jamais écrite).

Sans TGT_UPDATE_KEY : maj.json est écrit SANS signature et la fabrication continue. Les jeux diront alors seulement
« nouvelle version disponible » avec le lien : ils n'installent rien qui ne soit pas signé.
Garde-fou : si la clé privée ne correspond pas à la clé publique embarquée dans le jeu (pc/tg/maj_cle.py), le script
s'arrête en erreur (une signature que les jeux refuseraient ne doit pas être publiée en silence).
"""
import argparse
import base64
import binascii
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import signature  # noqa: E402
from tg import maj, maj_cle, maj_signature  # noqa: E402

SECRET = "TGT_UPDATE_KEY"


def manifeste(version, fichiers, date=None):
    """Les octets de maj.json."""
    if maj.version_tuple(version) is None:
        raise SystemExit(f"✖ version mal écrite : {version!r} (attendu : 0.1.123)")
    liste = []
    for f in fichiers:
        p = Path(f)
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for bloc in iter(lambda: fh.read(1 << 20), b""):
                h.update(bloc)
        liste.append({"nom": p.name, "taille": p.stat().st_size, "sha256": h.hexdigest()})
    m = {"format": 1, "projet": maj.PROJET, "canal": "stable", "version": version,
         "date": date or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "fichiers": liste}
    octets = (json.dumps(m, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    if maj.lire_manifeste(octets) is None:
        raise SystemExit("✖ le manifeste fabriqué ne serait pas accepté par le jeu (nom de fichier, taille ?)")
    return octets


def graine_du_secret(texte):
    """Le secret (base64 de 32 octets) → la graine, ou une erreur claire (sans jamais afficher le secret)."""
    try:
        g = base64.b64decode(texte.strip().encode("ascii"), validate=True)
    except (ValueError, binascii.Error, UnicodeError):
        g = b""
    if len(g) != 32:
        raise SystemExit(f"✖ le secret {SECRET} n'est pas une clé valide (attendu : 32 octets en base64, "
                         "tels qu'affichés par outils/maj/creer_cle.py)")
    return g


def main():
    ap = argparse.ArgumentParser(description="Manifeste et signature des mises à jour.")
    ap.add_argument("--version", required=True)
    ap.add_argument("--sortie", default=".")
    ap.add_argument("fichiers", nargs="+")
    a = ap.parse_args()
    sortie = Path(a.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    octets = manifeste(a.version, a.fichiers)
    (sortie / "maj.json").write_bytes(octets)
    sig = sortie / "maj.json.sig"
    if sig.exists():
        sig.unlink()
    print(f"✓ maj.json : version {a.version}, {len(a.fichiers)} fichier(s)")
    secret = os.environ.get(SECRET, "")
    if not secret.strip():
        print(f"⚠ pas de secret {SECRET} : maj.json est publié SANS signature.")
        print("  Les jeux montreront seulement le lien de téléchargement (ils n'installent rien de non signé).")
        return
    graine = graine_du_secret(secret)
    publique = base64.b64encode(signature.cle_publique(graine)).decode("ascii")
    if maj_cle.CLE_PUBLIQUE and maj_cle.CLE_PUBLIQUE != publique:
        raise SystemExit(f"✖ le secret {SECRET} ne correspond pas à la clé publique du dépôt (pc/tg/maj_cle.py) : "
                         "les jeux refuseraient cette signature. Rien n'a été signé.")
    s64 = base64.b64encode(signature.signer(graine, octets)).decode("ascii")
    if not maj_signature.verifier_b64(publique, octets, s64):
        raise SystemExit("✖ la signature fabriquée ne se vérifie pas : rien n'a été signé.")
    sig.write_text(s64 + "\n", encoding="ascii")
    print("✓ maj.json.sig : signature Ed25519 vérifiée")
    if not maj_cle.CLE_PUBLIQUE:
        print("⚠ la clé publique du dépôt est encore vide (pc/tg/maj_cle.py) : les jeux de cette version n'installeront")
        print("  rien tout seuls. Committer la clé publique écrite par outils/maj/creer_cle.py.")


if __name__ == "__main__":
    main()

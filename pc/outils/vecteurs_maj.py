"""Les vecteurs communs de la mise à jour depuis le jeu (Python ↔ Kotlin) : donnees/maj/vecteurs.json.

    python3 pc/outils/vecteurs_maj.py              écrit les vecteurs (depuis pc/tg/maj.py)
    python3 pc/outils/vecteurs_maj.py --verifier   code de sortie 1 si le fichier n'est plus à jour

Comparaison de versions, signatures Ed25519 (les 3 premiers vecteurs de la RFC 8032) et décisions : manifeste signé et
plus récent, même version, version plus ancienne (jamais de retour en arrière), manifeste falsifié, signature d'une
autre clé, pas de signature, pas de clé embarquée (jamais d'installation), manifestes mal faits.
tests/jvm/Maj.kt rejoue ce fichier avec MajLogique.kt ; pc/outils/test_maj.py avec maj.py.

Les deux clés « privées » ci-dessous sont celles des vecteurs PUBLICS de la RFC 8032 (tout le monde les connaît) :
elles ne servent qu'à ces tests, jamais à signer une vraie version.
"""
import base64
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "pc"))
sys.path.insert(0, str(RACINE / "outils" / "maj"))

import signature  # noqa: E402
from tg import maj  # noqa: E402

FICHIER = RACINE / "donnees" / "maj" / "vecteurs.json"
RFC = [("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
       ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
       ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
        "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
        "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a")]
GRAINE, AUTRE = bytes.fromhex(RFC[0][0]), bytes.fromhex(RFC[1][0])
CLE = base64.b64encode(signature.cle_publique(GRAINE)).decode()
SHA = ["a" * 64, "b" * 64, "0123456789abcdef" * 4]
VERSIONS = [("0.1.10", "0.1.9", True), ("0.1.9", "0.1.10", False), ("0.1.9", "0.1.9", False), ("0.2.0", "0.1.999", True),
            ("1.0", "0.9.9", True), ("0.1", "0.1.0", False), ("0.1.0", "0.1", False), ("0.1.0.1", "0.1", True),
            ("0.1.123", "0.1.122", True), ("0.1.9-beta", "0.1.8", False), ("v0.1.9", "0.1.8", False), ("", "0.1", False),
            ("0.1.9", "", False), ("0.1.9 ", "0.1.8", False), ("0.1.9\n", "0.1.8", False), ("٠.١.٩", "0.1.8", False),
            ("0.1.9", "0.1.x", False), ("1", "0.1", False), ("0.01.10", "0.1.9", True), ("0.1.1234567890", "0.1.9", False)]


def manifeste(version="0.1.124", **plus):
    m = {"format": 1, "projet": "terminagotchi", "canal": "stable", "version": version, "date": "2026-11-28T12:00:00Z",
         "fichiers": [{"nom": "terminagotchi.apk", "taille": 51234567, "sha256": SHA[0]},
                      {"nom": "terminagotchi.pyz", "taille": 9123456, "sha256": SHA[1]},
                      {"nom": "terminagotchi-installeur.exe", "taille": 23456789, "sha256": SHA[2]}]}
    m.update(plus)
    return json.dumps(m, ensure_ascii=False, indent=1) + "\n"


def signe(texte, graine=GRAINE):
    return base64.b64encode(signature.signer(graine, texte.encode("utf-8"))).decode()


def cas():
    bon = manifeste()
    un = lambda **f: [dict({"nom": "terminagotchi.apk", "taille": 10, "sha256": SHA[0]}, **f)]
    out = []

    def ajoute(nom, courante, texte, sig, cle, forme="android"):
        out.append({"nom": nom, "courante": courante, "manifeste": texte, "signature": sig, "cle": cle, "forme": forme})

    for forme in ("android", "pyz", "windows"):
        ajoute(f"signé et plus récent ({forme}) : on peut installer", "0.1.123", bon, signe(bon), CLE, forme)
    ajoute("signé, même version : à jour", "0.1.124", bon, signe(bon), CLE)
    ajoute("signé, version plus ANCIENNE que la nôtre : jamais de retour en arrière", "0.1.200", bon, signe(bon), CLE)
    ajoute("signé, vieille version rejouée (0.1.5) : jamais de retour en arrière", "0.1.123", manifeste("0.1.5"), signe(manifeste("0.1.5")), CLE)
    faux = bon.replace(SHA[0], "c" * 64)
    ajoute("manifeste falsifié après la signature (empreinte changée) : refusé", "0.1.123", faux, signe(bon), CLE)
    ajoute("manifeste falsifié (version gonflée) : refusé", "0.1.123", bon.replace("0.1.124", "0.1.999"), signe(bon), CLE)
    ajoute("un espace ajouté à la fin du manifeste : refusé", "0.1.123", bon + " ", signe(bon), CLE)
    ajoute("signature faite avec une AUTRE clé : refusé", "0.1.123", bon, signe(bon, AUTRE), CLE)
    ajoute("signature qui n'est pas du base64 : refusé", "0.1.123", bon, "ceci n'est pas une signature", CLE)
    ajoute("signature trop courte : refusé", "0.1.123", bon, base64.b64encode(b"x" * 32).decode(), CLE)
    retournee = bytearray(base64.b64decode(signe(bon)))
    retournee[5] ^= 1
    ajoute("signature avec un bit changé : refusé", "0.1.123", bon, base64.b64encode(bytes(retournee)).decode(), CLE)
    ajoute("clé embarquée, pas de signature publiée : seulement le lien", "0.1.123", bon, None, CLE)
    ajoute("clé embarquée, signature vide : seulement le lien", "0.1.123", bon, "", CLE)
    ajoute("PAS de clé embarquée, manifeste signé : seulement le lien (jamais d'installation)", "0.1.123", bon, signe(bon), "")
    ajoute("PAS de clé embarquée, pas de signature : seulement le lien", "0.1.123", bon, None, "")
    ajoute("PAS de clé embarquée, même version : à jour", "0.1.124", bon, None, "")
    ajoute("clé embarquée illisible : refusé", "0.1.123", bon, signe(bon), "pas-une-cle")
    sans = manifeste(fichiers=un(nom="terminagotchi.pyz"))
    ajoute("signé, plus récent, mais pas de fichier pour cette forme : seulement le lien", "0.1.123", sans, signe(sans), CLE)
    ajoute("version de l'appli inconnue : illisible", "", bon, signe(bon), CLE)
    ajoute("version de l'appli mal écrite : illisible", "essai-12", bon, signe(bon), CLE)
    mauvais = {"pas du JSON": "{ceci n'est pas du JSON", "une liste": "[1, 2]", "autre projet": manifeste(projet="rembobine"),
               "canal d'essai": manifeste(canal="essai"), "format 2": manifeste(format=2), "format « 1 » en texte": manifeste(format="1"),
               "version mal écrite": manifeste("0.1.x"), "version absente": manifeste(version=None),
               "fichiers absents": manifeste(fichiers=None), "nom avec un dossier": manifeste(fichiers=un(nom="../terminagotchi.apk")),
               "nom avec une barre": manifeste(fichiers=un(nom="a/terminagotchi.apk")), "empreinte en majuscules": manifeste(fichiers=un(sha256="A" * 64)),
               "empreinte trop courte": manifeste(fichiers=un(sha256="a" * 63)), "taille zéro": manifeste(fichiers=un(taille=0)),
               "taille négative": manifeste(fichiers=un(taille=-5)), "taille en texte": manifeste(fichiers=un(taille="10")),
               "taille à virgule": manifeste(fichiers=un(taille=10.5)), "taille énorme": manifeste(fichiers=un(taille=maj.MAX_FICHIER + 1)),
               "deux fois le même nom": manifeste(fichiers=un() + un()), "un fichier qui n'est pas un objet": manifeste(fichiers=["terminagotchi.apk"]),
               "vide": ""}
    for nom, texte in mauvais.items():
        ajoute(f"manifeste mal fait ({nom}), sans signature : illisible", "0.1.123", texte, None, "")
        ajoute(f"manifeste mal fait ({nom}), pourtant bien signé : illisible", "0.1.123", texte, signe(texte), CLE)
    for c in out:
        r = maj.decider(c["courante"], c["manifeste"].encode("utf-8"), c["signature"], c["cle"], c["forme"])
        c["attendu"] = {"etat": r["etat"], "version": r["version"], "fichier": r["fichier"][0] if r["fichier"] else None}
    return out


def vecteurs():
    return {"note": "pc/outils/vecteurs_maj.py — clés d'essai PUBLIQUES (RFC 8032), jamais utilisées pour une vraie version",
            "cle": CLE,
            "versions": [{"a": a, "b": b, "plus_recente": maj.plus_recente(a, b)} for a, b, _ in VERSIONS],
            "rfc8032": [{"cle": pk, "message": m, "signature": s} for _sk, pk, m, s in RFC],
            "decisions": cas()}


def texte():
    return json.dumps(vecteurs(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    if "--verifier" in sys.argv:
        if not FICHIER.is_file() or FICHIER.read_text(encoding="utf-8") != texte():
            print("✖ donnees/maj/vecteurs.json n'est plus à jour : python3 pc/outils/vecteurs_maj.py")
            sys.exit(1)
        print("donnees/maj/vecteurs.json : à jour")
    else:
        FICHIER.parent.mkdir(parents=True, exist_ok=True)
        FICHIER.write_text(texte(), encoding="utf-8")
        print(f"{FICHIER.relative_to(RACINE)} : {len(vecteurs()['decisions'])} décisions, {len(VERSIONS)} comparaisons de versions")

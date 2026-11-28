"""Signer en Ed25519 (RFC 8032) avec Python seul, pour la fabrication : outils/maj/signer.py et creer_cle.py.

La clé privée est une « graine » de 32 octets (en base64 dans le secret GitHub TGT_UPDATE_KEY). Les calculs de la
courbe sont ceux du jeu (pc/tg/maj_signature.py, qui ne sait que vérifier) : ce fichier-ci n'est jamais embarqué.
Remarque : ce code n'est pas « à temps constant » ; il ne tourne que sur la machine de fabrication, jamais chez les
joueurs.
"""
import base64
import binascii
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pc"))
from tg import maj_signature as ed  # noqa: E402


def graine_du_texte(texte):
    """Le texte du secret TGT_UPDATE_KEY → la graine (32 octets), ou None s'il est mal formé.
    Espaces et retours à la ligne (même au milieu, copier-coller) sont retirés ; puis du base64 standard strict,
    exactement 32 octets une fois décodé (ce que donne `openssl rand -base64 32` ou creer_cle.py)."""
    try:
        propre = "".join((texte or "").split())
        g = base64.b64decode(propre.encode("ascii"), validate=True)
    except (ValueError, binascii.Error, UnicodeError):
        return None
    return g if len(g) == 32 else None


def _secret(graine):
    h = hashlib.sha512(graine).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def cle_publique(graine):
    if len(graine) != 32:
        raise ValueError("la clé privée doit faire 32 octets")
    a, _ = _secret(graine)
    return ed.encoder(ed.multiplier(a, ed.BASE))


def signer(graine, message):
    a, prefixe = _secret(graine)
    pub = ed.encoder(ed.multiplier(a, ed.BASE))
    r = int.from_bytes(hashlib.sha512(prefixe + message).digest(), "little") % ed.L
    grand_r = ed.encoder(ed.multiplier(r, ed.BASE))
    h = int.from_bytes(hashlib.sha512(grand_r + pub + message).digest(), "little") % ed.L
    s = (r + h * a) % ed.L
    return grand_r + s.to_bytes(32, "little")

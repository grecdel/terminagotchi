"""Vérifier une signature Ed25519 (RFC 8032) avec Python seul : le jeu n'embarque aucune bibliothèque.

    verifier(cle_publique, message, signature) -> True / False          (octets : 32, n'importe, 64)
    verifier_b64(cle_b64, message, signature_b64) -> True / False       (clé et signature en base64)

Sert à la mise à jour depuis le jeu (maj.py) : la fabrication signe le petit fichier maj.json avec une clé privée
gardée dans un secret GitHub, le jeu vérifie avec la clé publique embarquée (maj_cle.py). Ici, on ne sait QUE vérifier :
signer se fait dans outils/maj/ (jamais dans le jeu). Mêmes calculs que MajLogique.kt (Android) ; vecteurs de la
RFC 8032 dans pc/outils/test_maj.py.
"""
import base64
import binascii
import hashlib

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
RACINE_M1 = pow(2, (P - 1) // 4, P)


def _x(y, signe):
    """L'abscisse d'un point d'ordonnée y (ou None s'il n'y a pas de tel point)."""
    if y >= P:
        return None
    x2 = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    if x2 == 0:
        return None if signe else 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0:
        x = x * RACINE_M1 % P
    if (x * x - x2) % P != 0:
        return None
    if (x & 1) != signe:
        x = P - x
    return x


_BY = 4 * pow(5, P - 2, P) % P
_BX = _x(_BY, 0)
BASE = (_BX, _BY, 1, _BX * _BY % P)          # le point de base, en coordonnées étendues (X, Y, Z, T)
NEUTRE = (0, 1, 1, 0)


def additionner(a, b):
    A = (a[1] - a[0]) * (b[1] - b[0]) % P
    B = (a[1] + a[0]) * (b[1] + b[0]) % P
    C = 2 * a[3] * b[3] * D % P
    Dd = 2 * a[2] * b[2] % P
    E, F, G, H = B - A, Dd - C, Dd + C, B + A
    return (E * F % P, G * H % P, F * G % P, E * H % P)


def multiplier(n, pt):
    q = NEUTRE
    while n > 0:
        if n & 1:
            q = additionner(q, pt)
        pt = additionner(pt, pt)
        n >>= 1
    return q


def egaux(a, b):
    return (a[0] * b[2] - b[0] * a[2]) % P == 0 and (a[1] * b[2] - b[1] * a[2]) % P == 0


def decoder(octets):
    """32 octets → un point de la courbe, ou None."""
    if len(octets) != 32:
        return None
    y = int.from_bytes(octets, "little")
    signe = y >> 255
    y &= (1 << 255) - 1
    x = _x(y, signe)
    if x is None:
        return None
    return (x, y, 1, x * y % P)


def encoder(pt):
    zi = pow(pt[2], P - 2, P)
    x, y = pt[0] * zi % P, pt[1] * zi % P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def verifier(cle, message, signature):
    """Vrai seulement si `signature` (64 octets) est bien celle de `message` pour la clé publique `cle` (32 octets)."""
    try:
        if len(cle) != 32 or len(signature) != 64:
            return False
        a = decoder(bytes(cle))
        r = decoder(bytes(signature[:32]))
        if a is None or r is None:
            return False
        s = int.from_bytes(signature[32:], "little")
        if s >= L:                              # une seule écriture possible par signature
            return False
        h = int.from_bytes(hashlib.sha512(bytes(signature[:32]) + bytes(cle) + bytes(message)).digest(), "little") % L
        return egaux(multiplier(s, BASE), additionner(r, multiplier(h, a)))
    except Exception:                           # noqa: BLE001 — au moindre doute : non
        return False


def de_base64(texte, taille):
    """Du base64 strict → exactement `taille` octets, sinon None."""
    try:
        o = base64.b64decode((texte or "").strip().encode("ascii"), validate=True)
    except (ValueError, binascii.Error, UnicodeError, AttributeError):
        return None
    return o if len(o) == taille else None


def verifier_b64(cle_b64, message, signature_b64):
    cle, sig = de_base64(cle_b64, 32), de_base64(signature_b64, 64)
    if cle is None or sig is None:
        return False
    return verifier(cle, message, sig)

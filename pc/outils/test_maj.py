"""La mise à jour depuis le jeu (pc/tg/maj.py, outils/maj/), sur PC.

    python3 pc/outils/test_maj.py          (crée son propre HOME temporaire ; AUCUNE connexion : le réseau est simulé)

  1. Ed25519 : les vecteurs de la RFC 8032 ; signer puis vérifier ; un bit changé = refusé ;
  2. les vecteurs communs avec Android (donnees/maj/vecteurs.json) : comparaison de versions, manifeste falsifié
     refusé, signature d'une autre clé refusée, version plus ancienne refusée, pas de clé = jamais d'installation ;
  3. la promesse : coupée par défaut (aucune connexion tentée), la question posée UNE fois, « non » = aucune
     connexion, jamais en séance de classe, jamais depuis le code source ; hors ligne : silencieux ;
  4. ce qui part sur internet : seulement une lecture en https, « User-Agent: terminagotchi-maj », rien d'autre ;
  5. de bout en bout avec deux vrais .pyz (0.1.5 → 0.1.6) : téléchargement, taille + empreinte, essai de démarrage,
     remplacement d'un seul geste, l'ancienne gardée en « .ancien », retour arrière (à la main, et tout seul si la
     nouvelle plante) ; fichier abîmé, trop gros, qui ne démarre pas, qui n'est pas la version annoncée : refusés et
     l'ancien jeu intact ; dossier non modifiable : le fichier vérifié est gardé ailleurs ; clé vide : rien d'installé ;
  6. Windows : le nouvel installeur vérifié est rangé, jamais lancé sans accord ;
  7. les outils : creer_cle.py (clé privée affichée une fois, jamais écrite ; refuse d'écraser), signer.py (sans
     secret : pas de signature et pas d'erreur ; mauvais secret : erreur ; secret jamais affiché), poser_version.py ;
  8. la clé publique est la même pour le PC et Android ; le dépôt ne contient aucune clé privée.
"""
import base64
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import zipapp
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="tg_maj_test_"))
os.environ["HOME"] = str(TMP / "maison")
os.environ["USERPROFILE"] = os.environ["HOME"]
os.environ["LANG"] = "fr_FR.UTF-8"
(TMP / "maison").mkdir()
sys.dont_write_bytecode = True
RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "pc"))
sys.path.insert(0, str(RACINE / "outils" / "maj"))

CONNEXIONS = []


def _espion(self, adresse):
    CONNEXIONS.append(adresse)
    raise OSError("test : réseau interdit")


socket.socket.connect = _espion
socket.create_connection = lambda adresse, *a, **k: (CONNEXIONS.append(adresse), (_ for _ in ()).throw(OSError("test")))[1]

import signature  # noqa: E402
from tg import core, langue, maj, maj_cle, maj_signature, maj_version  # noqa: E402

langue.definir("fr")
ok = ko = 0


def verifier(cond, msg):
    global ok, ko
    ok, ko = (ok + 1, ko) if cond else (ok, ko + 1)
    print(("  ✔ " if cond else "  ✖ ") + msg)


def titre(t):
    print("\n" + t)


V = json.loads((RACINE / "donnees" / "maj" / "vecteurs.json").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- 1. Ed25519
titre("1. Ed25519 (RFC 8032)")
bon = all(maj_signature.verifier(bytes.fromhex(v["cle"]), bytes.fromhex(v["message"]), bytes.fromhex(v["signature"]))
          for v in V["rfc8032"])
verifier(bon and len(V["rfc8032"]) == 3, "les 3 vecteurs de la RFC 8032 sont acceptés")
v = V["rfc8032"][2]
cle, msg, sig = (bytes.fromhex(v[k]) for k in ("cle", "message", "signature"))
verifier(not maj_signature.verifier(cle, msg + b"x", sig) and not maj_signature.verifier(cle, msg, sig[:63] + bytes([sig[63] ^ 1]))
         and not maj_signature.verifier(cle, msg, sig[:10]) and not maj_signature.verifier(cle[:31], msg, sig)
         and not maj_signature.verifier(bytes(32), msg, sig) and not maj_signature.verifier(b"\xff" * 32, msg, sig),
         "message changé, signature changée, tailles fausses, clés impossibles : refusés")
grand_s = sig[:32] + (int.from_bytes(sig[32:], "little") + maj_signature.L).to_bytes(32, "little")
verifier(not maj_signature.verifier(cle, msg, grand_s), "la même signature écrite autrement (S + L) : refusée")
graine = os.urandom(32)
pub = signature.cle_publique(graine)
m = os.urandom(200)
verifier(maj_signature.verifier(pub, m, signature.signer(graine, m)) and not maj_signature.verifier(pub, m + b"!", signature.signer(graine, m)),
         "une paire jetable : signer (outils/maj) puis vérifier (le jeu)")
try:
    from cryptography.hazmat.primitives import serialization as _ser
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.from_private_bytes(graine)
    verifier(k.sign(m) == signature.signer(graine, m)
             and k.public_key().public_bytes(_ser.Encoding.Raw, _ser.PublicFormat.Raw) == pub,
             "même clé publique et même signature que la bibliothèque « cryptography » (OpenSSL)")
except ImportError:
    print("  (bibliothèque « cryptography » absente : comparaison avec OpenSSL sautée)")
verifier(maj_signature.verifier_b64(base64.b64encode(pub).decode(), m, base64.b64encode(signature.signer(graine, m)).decode() + "\n")
         and not maj_signature.verifier_b64("", m, "") and not maj_signature.verifier_b64(None, m, None)
         and not maj_signature.verifier_b64("@@@", m, "###"), "en base64 ; vide ou illisible : refusé, jamais d'erreur")

# ---------------------------------------------------------------- 2. vecteurs communs
titre("2. Vecteurs communs avec Android (donnees/maj/vecteurs.json)")
r = subprocess.run([sys.executable, str(RACINE / "pc/outils/vecteurs_maj.py"), "--verifier"], capture_output=True, text=True)
verifier(r.returncode == 0, "le fichier des vecteurs est à jour (vecteurs_maj.py --verifier)")
faux = [x for x in V["versions"] if maj.plus_recente(x["a"], x["b"]) != x["plus_recente"]]
verifier(not faux and len(V["versions"]) >= 20, f"{len(V['versions'])} comparaisons de versions {faux[:2]}")
verifier(maj.plus_recente("0.1.10", "0.1.9") and not maj.plus_recente("0.1.9", "0.1.10") and not maj.plus_recente("0.1.9", "0.1.9")
         and not maj.plus_recente("0.1.9-beta", "0.1.8") and not maj.plus_recente("٠.١.٩", "0.1.8"),
         "0.1.10 > 0.1.9 (des nombres, pas du texte) ; même version : non ; version mal écrite : non")
faux = []
for c in V["decisions"]:
    d = maj.decider(c["courante"], c["manifeste"].encode("utf-8"), c["signature"], c["cle"], c["forme"])
    if {"etat": d["etat"], "version": d["version"], "fichier": d["fichier"][0] if d["fichier"] else None} != c["attendu"]:
        faux.append(c["nom"])
verifier(not faux, f"{len(V['decisions'])} décisions {faux[:2]}")
par_etat = {}
for c in V["decisions"]:
    par_etat.setdefault(c["attendu"]["etat"], []).append(c)
verifier(all(c["cle"] and c["signature"] for c in par_etat["verifiee"]) and len(par_etat["verifiee"]) == 3,
         "« on peut installer » seulement avec une clé embarquée ET une bonne signature")
verifier(all(c["attendu"]["etat"] != "verifiee" for c in V["decisions"] if not c["cle"]),
         "clé publique vide : jamais d'installation (au mieux « nouvelle version », avec le lien)")
verifier(sum("falsifié" in c["nom"] for c in par_etat["refusee"]) >= 2 and any("AUTRE clé" in c["nom"] for c in par_etat["refusee"]),
         "manifeste falsifié et signature d'une autre clé : refusés")
verifier(sum("retour en arrière" in c["nom"] for c in par_etat["a_jour"]) == 2,
         "une version plus ancienne, même bien signée, n'est jamais proposée")

# ---------------------------------------------------------------- un faux internet
PAGES = {}
DEMANDES = []


class _Reponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _faux_ouvrir(url, delai):
    DEMANDES.append(url)
    if not url.startswith("https://") or url not in PAGES:
        raise OSError("404")
    return _Reponse(PAGES[url])


def publier(version, fichiers, graine=None, date="2026-11-28T12:00:00Z"):
    """Une fausse page des versions : maj.json (+ .sig), et les fichiers sous leur adresse de version."""
    import signer
    for u in [u for u in PAGES if u.startswith(maj.URL_MANIFESTE)]:
        del PAGES[u]
    octets = signer.manifeste(version, fichiers, date)
    PAGES[maj.URL_MANIFESTE] = octets
    if graine:
        PAGES[maj.URL_MANIFESTE + ".sig"] = base64.b64encode(signature.signer(graine, octets)) + b"\n"
    for f in fichiers:
        PAGES[maj.URL_FICHIER.format(version=version, nom=Path(f).name)] = Path(f).read_bytes()
    return octets


def silence(fn, *a, **k):
    tampon = io.StringIO()
    with contextlib.redirect_stdout(tampon):
        r = fn(*a, **k)
    return r, tampon.getvalue()


# ---------------------------------------------------------------- 3. la promesse
titre("3. La promesse : coupée par défaut, proposée une fois, jamais en classe")
verifier(maj.archive() is None and maj.forme() == "source" and not maj.disponible(),
         "depuis le code source : pas de mise à jour intégrée")
texte, quitter = maj.commande(["on"])
verifier("ne se met pas à jour toute seule" in texte and not maj.lire_etat().get("active") and not quitter,
         "… et `tg maj on` le dit sans rien activer")
verifier(maj.chercher()["etat"] == "indisponible" and not CONNEXIONS, "… et `tg maj chercher` n'ouvre aucune connexion")
verifier(maj_cle.CLE_PUBLIQUE == "" or len(base64.b64decode(maj_cle.CLE_PUBLIQUE)) == 32,
         "la clé publique du dépôt est vide (pas encore de clé) ou fait bien 32 octets")
verifier(maj_version.VERSION == "" and maj_version.CANAL == "",
         "dans le dépôt, la version du jeu PC est vide (posée par la fabrication seulement)")

# à partir d'ici : comme si on était un vrai .pyz stable, version 0.1.5, avec une clé d'essai jetable
GRAINE = os.urandom(32)
AUTRE = os.urandom(32)
maj_cle.CLE_PUBLIQUE = base64.b64encode(signature.cle_publique(GRAINE)).decode()
maj_version.VERSION, maj_version.CANAL = "0.1.5", "stable"
JEU = TMP / "jeu"
JEU.mkdir()


def fabriquer_pyz(version, sortie, casser=None):
    """Un vrai .pyz du jeu (python -m zipapp pc), avec sa version et la clé d'essai."""
    src = TMP / f"src_{version}_{'casse' if casser else 'bon'}"
    shutil.copytree(RACINE / "pc", src, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "outils"))
    f = src / "tg" / "maj_version.py"
    f.write_text(re.sub(r'^CANAL = ""', 'CANAL = "stable"', re.sub(r'^VERSION = ""', f'VERSION = "{version}"',
                 f.read_text(encoding="utf-8"), flags=re.M), flags=re.M), encoding="utf-8")
    f = src / "tg" / "maj_cle.py"
    f.write_text(re.sub(r'CLE_PUBLIQUE = "[^"]*"', f'CLE_PUBLIQUE = "{maj_cle.CLE_PUBLIQUE}"', f.read_text(encoding="utf-8")),
                 encoding="utf-8")
    if casser:
        (src / "tg" / "app.py").write_text(casser, encoding="utf-8")
    zipapp.create_archive(src, sortie, interpreter=None)
    shutil.rmtree(src)
    return sortie


DEPOT_FAUX = TMP / "publie"
DEPOT_FAUX.mkdir()
ANCIEN = fabriquer_pyz("0.1.5", DEPOT_FAUX / "ancien.pyz")
NOUVEAU = fabriquer_pyz("0.1.6", DEPOT_FAUX / "terminagotchi.pyz")
PYZ = JEU / "terminagotchi.pyz"
shutil.copy(ANCIEN, PYZ)
maj.archive = lambda: PYZ if PYZ.is_file() else None
maj._ouvrir = _faux_ouvrir
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()

verifier(maj.forme() == "pyz" and maj.disponible() and maj.version() == "0.1.5", "un .pyz stable : la mise à jour existe")
verifier(not maj.active() and maj.lire_etat() == {}, "… mais elle est COUPÉE par défaut")
silence(maj.chercher_en_fond)
verifier(not DEMANDES and not CONNEXIONS, "coupée : aucune recherche en fond, aucune connexion")
_, dit = silence(maj.au_lancement, lambda q: "oui")
verifier(dit == "" and not maj.lire_etat().get("demande") and not DEMANDES,
         "pas encore de créature : la question n'est pas posée (jamais pendant l'intro)")

# une créature éclose
with core.verrou():
    st = core.migrate(core.new_state("Pixel", "fr"))
    from tg import intro
    intro.i_(st)["etat"] = "fini"
    core.save(st)
publier("0.1.6", [NOUVEAU], GRAINE)
questions = []
_, dit = silence(maj.au_lancement, lambda q: (questions.append(q), "non")[1])
verifier("Chercher les nouvelles versions du jeu sur internet ?".lower() in dit.lower() and "Rien d'autre n'est envoyé." in dit
         and len(questions) == 1, "créature éclose : la question est posée, avec « Rien d'autre n'est envoyé. »")
verifier(maj.lire_etat().get("active") is False and maj.lire_etat().get("demande") is True and not DEMANDES and not CONNEXIONS,
         "réponse « non » : coupée, et toujours aucune connexion")
_, dit = silence(maj.au_lancement, lambda q: (questions.append(q), "oui")[1])
verifier(dit == "" and len(questions) == 1 and not DEMANDES, "la question n'est posée qu'UNE fois")
verifier("non" in maj.ligne_reglage() and "Mises à jour par internet" in maj.ligne_reglage(), "le réglage dit « non »")
texte, _ = maj.commande(["on"])
verifier(maj.active() and "une fois par jour" in texte and "Rien d'autre n'est envoyé" in texte, "`tg maj on` : activée, et la promesse est redite")
texte, _ = maj.commande(["off"])
verifier(not maj.active() and "ne se connecte pas" in texte, "`tg maj off` : coupée")

# en classe
maj.commande(["on"])
core.modifier(lambda s: s.__setitem__("classe", {"code": "00-K", "pseudo": "Lynx42"}))
DEMANDES.clear()
verifier(maj.en_classe() and not maj.active(), "séance de classe en cours : la recherche est coupée d'office")
texte, _ = maj.commande(["chercher"])
_, dit = silence(maj.au_lancement, lambda q: "oui")
verifier("séance de classe" in texte and dit == "" and not DEMANDES and not CONNEXIONS,
         "… même « chercher maintenant » n'ouvre aucune connexion")
core.modifier(lambda s: s.pop("classe"))
verifier(maj.active(), "la séance finie, le réglage d'avant revient")

# hors ligne
SAUVE_PAGES = dict(PAGES)
PAGES.clear()
maj.regler(derniere=0)
(res, dit) = silence(maj.chercher)
verifier(res["etat"] == "hors_ligne" and dit == "", "hors ligne : « pas de réponse », aucune erreur")
maj.regler(derniere=0)
_, dit = silence(maj.au_lancement, lambda q: "oui")
verifier(dit == "", "hors ligne au lancement : le jeu ne dit rien")
derniere = maj.lire_etat().get("derniere", 0)
DEMANDES.clear()
silence(maj.au_lancement, lambda q: "oui")
verifier(derniere > 0 and not DEMANDES, "… et ne réessaie pas avant le lendemain (une recherche par jour au plus)")
verifier("Pas de réponse d'internet" in maj.commande(["chercher"])[0], "`tg maj chercher` hors ligne : une phrase simple")
PAGES.update(SAUVE_PAGES)

# ---------------------------------------------------------------- 4. ce qui part sur internet
titre("4. Ce qui part sur internet")
import urllib.request  # noqa: E402
import importlib  # noqa: E402
vrai_ouvrir = importlib.reload(importlib.import_module("tg.maj"))._ouvrir      # la vraie fonction, relue du fichier
maj = sys.modules["tg.maj"]
maj.archive = lambda: PYZ if PYZ.is_file() else None
vues = []
ancienne_ouverture = urllib.request.OpenerDirector.open


def _capture(self, req, data=None, timeout=None):
    vues.append((req.full_url, dict(req.header_items()), req.get_method(), req.data, timeout))
    raise OSError("test")


urllib.request.OpenerDirector.open = _capture
with contextlib.suppress(OSError):
    vrai_ouvrir(maj.URL_MANIFESTE, 4)
urllib.request.OpenerDirector.open = ancienne_ouverture
url, entetes, methode, corps, delai = vues[0]
verifier(url == "https://github.com/grecdel/terminagotchi/releases/latest/download/maj.json" and methode == "GET" and corps is None,
         "une simple lecture (GET) de la page publique des versions, sans rien envoyer")
verifier(entetes == {"User-agent": "terminagotchi-maj", "Accept": "*/*"} and delai == 4,
         f"en-têtes : seulement « User-Agent: terminagotchi-maj » (ni système, ni version, ni identifiant) ; 4 s au plus")
refus = False
try:
    vrai_ouvrir("http://github.com/grecdel/terminagotchi/releases/latest/download/maj.json", 4)
except OSError:
    refus = True
verifier(refus and len(vues) == 1, "jamais en http simple : https seulement")
maj._ouvrir = _faux_ouvrir
DEMANDES.clear()
maj.chercher()
verifier(DEMANDES == [maj.URL_MANIFESTE, maj.URL_MANIFESTE + ".sig"], "une recherche = le manifeste et sa signature, rien d'autre")

# ---------------------------------------------------------------- 5. de bout en bout
titre("5. De bout en bout : 0.1.5 → 0.1.6 (deux vrais .pyz)")
res = maj.chercher()
verifier(res["etat"] == "verifiee" and res["version"] == "0.1.6" and res["fichier"] == ("terminagotchi.pyz", NOUVEAU.stat().st_size, sha(NOUVEAU)),
         "nouvelle version signée trouvée : 0.1.6, avec la taille et l'empreinte du fichier")
verifier("Nouvelle version disponible : 0.1.6" in maj.texte_resultat(res) and "tg maj installer" in maj.texte_resultat(res)
         and "0.1.6" in maj.ligne_reglage(), "« Nouvelle version disponible : 0.1.6 », aussi dans ⚙ Options")


def intact():
    return sha(PYZ) == sha(ANCIEN) and not list(JEU.glob("*.nouveau")) and not list(JEU.glob("*.partiel"))


# a) fichier abîmé (un octet changé)
abime = bytearray(NOUVEAU.read_bytes())
abime[len(abime) // 2] ^= 1
url_fichier = maj.URL_FICHIER.format(version="0.1.6", nom="terminagotchi.pyz")
PAGES[url_fichier] = bytes(abime)
(code, _), _ = silence(maj.installer_pyz, res)
verifier(code == "echec" and intact(), "fichier téléchargé abîmé (empreinte fausse) : refusé, l'ancien jeu est intact, rien ne traîne")
# b) fichier plus gros qu'annoncé
PAGES[url_fichier] = NOUVEAU.read_bytes() + b"x" * 500000
(code, _), _ = silence(maj.installer_pyz, res)
verifier(code == "echec" and intact(), "fichier plus gros qu'annoncé : arrêté, refusé")
# c) fichier coupé
PAGES[url_fichier] = NOUVEAU.read_bytes()[:1000]
(code, _), _ = silence(maj.installer_pyz, res)
verifier(code == "echec" and intact(), "téléchargement coupé : refusé")
# d) manifeste falsifié pour faire passer un autre fichier
piege = TMP / "terminagotchi.pyz"
piege.write_bytes(b"PK\x05\x06" + bytes(18))
octets = publier("0.1.6", [piege], AUTRE)
res_faux = maj.chercher()
(texte, quitter), _ = silence(maj.installer, None)
verifier(res_faux["etat"] == "refusee" and "n'a pas pu être vérifiée" in texte and not quitter and intact(),
         "manifeste signé par une AUTRE clé : refusé, rien n'est téléchargé ni installé")
PAGES[maj.URL_MANIFESTE] = publier("0.1.6", [NOUVEAU], GRAINE).replace(sha(NOUVEAU).encode(), sha(piege).encode())
verifier(maj.chercher()["etat"] == "refusee", "manifeste modifié après sa signature : refusé")
# e) pas de signature publiée (fabrication sans secret)
publier("0.1.6", [NOUVEAU], None)
res_lien = maj.chercher()
(texte, quitter), _ = silence(maj.installer, None)
verifier(res_lien["etat"] == "lien" and maj.PAGE in texte and "0.1.6" in texte and intact(),
         "manifeste NON signé : « nouvelle version » et le lien vers la page, rien d'installé")
# f) clé publique vide (pas encore de clé) : même avec une bonne signature, rien n'est installé
publier("0.1.6", [NOUVEAU], GRAINE)
cle_essai, maj_cle.CLE_PUBLIQUE = maj_cle.CLE_PUBLIQUE, ""
DEMANDES.clear()
res_vide = maj.chercher()
(texte, quitter), _ = silence(maj.installer, None)
verifier(res_vide["etat"] == "lien" and maj.PAGE in texte and intact() and url_fichier not in DEMANDES
         and maj.telecharger(res_vide, JEU) is None,
         "clé publique VIDE : seulement le lien ; aucun téléchargement, aucune installation")
maj_cle.CLE_PUBLIQUE = cle_essai
# g) version plus ancienne, bien signée
publier("0.1.4", [NOUVEAU], GRAINE)
res_vieux = maj.chercher()
(texte, quitter), _ = silence(maj.installer, None)
verifier(res_vieux["etat"] == "a_jour" and "à jour" in texte and intact() and maj.lire_etat().get("connue") == "",
         "version publiée plus ANCIENNE (0.1.4), bien signée : « le jeu est à jour », jamais de retour en arrière")
publier("0.1.5", [NOUVEAU], GRAINE)
verifier(maj.chercher()["etat"] == "a_jour", "même version (0.1.5) : à jour")
# h) le fichier n'est pas la version annoncée (un 0.1.6 présenté comme 0.1.7)
publier("0.1.7", [NOUVEAU], GRAINE)
(code, _), _ = silence(maj.installer_pyz, maj.chercher())
verifier(code == "echec" and intact(), "fichier bien signé mais qui n'est pas la version annoncée : refusé")
# i) la nouvelle version ne démarre pas
CASSE = fabriquer_pyz("0.1.6", TMP / "casse" / "terminagotchi.pyz" if (TMP / "casse").mkdir() is None else None,
                      casser="raise RuntimeError('cette version ne démarre pas')\n")
publier("0.1.6", [CASSE], GRAINE)
(code, _), _ = silence(maj.installer_pyz, maj.chercher())
verifier(code == "echec" and intact(), "nouvelle version bien signée mais qui ne démarre pas : jamais mise en place")
# j) dossier non modifiable
publier("0.1.6", [NOUVEAU], GRAINE)
res = maj.chercher()
vrai_modifiable, maj._modifiable = maj._modifiable, lambda a: False
(code, garde), _ = silence(maj.installer_pyz, res)
verifier(code == "gardee" and intact() and Path(garde).parent == core.SAVE_DIR / "maj" and sha(garde) == sha(NOUVEAU)
         and Path(garde).name == "terminagotchi-0.1.6.pyz",
         "dossier du jeu non modifiable : le fichier vérifié est gardé dans ~/.terminagotchi/maj/")
(texte, quitter), _ = silence(maj.installer, None)
verifier("ne peut pas se remplacer" in texte and str(garde) in texte and not quitter, "… et le jeu dit où il est")
maj._modifiable = vrai_modifiable
# k) la vraie installation, avec la question
os.chmod(PYZ, 0o755)
reponses = []
(texte, quitter), dit = silence(maj.installer, lambda q: (reponses.append(q), "non")[1])
verifier(len(reponses) == 1 and "Installer la version 0.1.6 maintenant ?" in reponses[0] and "créature est gardée" in reponses[0]
         and intact() and not quitter, "« Installer la version 0.1.6 maintenant ? » · non : rien ne change")
(texte, quitter), dit = silence(maj.installer, lambda q: "oui")
ANCIEN_GARDE = JEU / "terminagotchi.pyz.ancien"
verifier(quitter and sha(PYZ) == sha(NOUVEAU) and ANCIEN_GARDE.is_file() and sha(ANCIEN_GARDE) == sha(ANCIEN),
         "oui : le .pyz est remplacé par la 0.1.6, l'ancienne version est gardée en « .ancien »")
verifier("Fichier vérifié" in texte and "Version 0.1.6 installée" in texte and str(ANCIEN_GARDE) in texte and "Relance le jeu" in texte,
         "… « Fichier vérifié », « Version 0.1.6 installée. Relance le jeu. » et où est l'ancienne")
verifier(sorted(p.name for p in JEU.iterdir()) == ["terminagotchi.pyz", "terminagotchi.pyz.ancien"] and (os.stat(PYZ).st_mode & 0o777) == 0o755,
         "rien d'autre ne traîne dans le dossier ; les droits du fichier sont gardés")
verifier(maj.lire_etat().get("essai", {}).get("version") == "0.1.6" and maj.lire_etat()["essai"]["depuis"] == "0.1.5",
         "la nouvelle version est « à l'essai » jusqu'à son premier lancement réussi")
env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
r = subprocess.run([sys.executable, str(PYZ), "maj"], capture_output=True, text=True, env=env, timeout=120)
verifier(r.returncode == 0 and "Version installée : 0.1.6" in r.stdout and "Mises à jour par internet : oui" in r.stdout,
         "le nouveau .pyz se lance pour de vrai : `tg maj` dit « Version installée : 0.1.6 »")
r = subprocess.run([sys.executable, str(PYZ), "aide", "tout"], capture_output=True, text=True, env=env, timeout=120)
verifier(r.returncode == 0 and "tg maj" in r.stdout, "`tg aide tout` parle de `tg maj`")
# l) la nouvelle version plante à son premier lancement : l'ancienne revient toute seule
maj_version.VERSION = "0.1.6"
verifier("l'ancienne est revenue" in maj.apres_plantage() and sha(PYZ) == sha(ANCIEN) and not ANCIEN_GARDE.exists()
         and "essai" not in maj.lire_etat() and maj.lire_etat().get("ignoree") == "0.1.6",
         "elle plante avant d'avoir été adoptée : l'ancienne version revient toute seule")
maj_version.VERSION = "0.1.5"
maj.regler(derniere=0, vue="")
_, dit = silence(maj.au_lancement, lambda q: "oui")
verifier(sha(PYZ) == sha(ANCIEN) and "Installer" not in dit, "… et cette version-là n'est plus proposée toute seule")
verifier(maj.apres_plantage() == "", "un plantage ordinaire (pas de version à l'essai) ne touche à rien")
# m) installation, adoption, puis retour à la main
(texte, quitter), _ = silence(maj.installer, None)
maj_version.VERSION = "0.1.6"
maj.confirmer_demarrage()
verifier(quitter and sha(PYZ) == sha(NOUVEAU) and "essai" not in maj.lire_etat() and maj.apres_plantage() == "" and sha(PYZ) == sha(NOUVEAU),
         "premier lancement réussi : la version est adoptée (un plantage plus tard ne la retire plus)")
texte, quitter = maj.commande(["retour"])
verifier(quitter and "L'ancienne version (0.1.5) est revenue" in texte and sha(PYZ) == sha(ANCIEN), "`tg maj retour` : l'ancienne version revient")
verifier("pas d'ancienne version" in maj.commande(["retour"])[0], "… une seule fois (il n'y a plus de « .ancien »)")
maj_version.VERSION = "0.1.5"
# n) au lancement : annoncée une fois par version
maj.ecrire_etat({"active": True, "demande": True})
vus = []
_, dit = silence(maj.au_lancement, lambda q: (vus.append(q), "non")[1])
verifier("Nouvelle version disponible : 0.1.6" in dit and len(vus) == 1 and intact(), "au lancement : « Nouvelle version disponible : 0.1.6 », une question")
maj.regler(derniere=0)
_, dit = silence(maj.au_lancement, lambda q: (vus.append(q), "non")[1])
verifier(dit == "" and len(vus) == 1, "… posée une seule fois par version (ensuite : ⚙ Options ou `tg maj`)")

# ---------------------------------------------------------------- 6. Windows
titre("6. Windows : le nouvel installeur")
EXE = DEPOT_FAUX / "terminagotchi-installeur.exe"
EXE.write_bytes(b"MZ" + os.urandom(4000))
publier("0.1.6", [NOUVEAU, EXE], GRAINE)
maj.forme = lambda: "windows"
(TMP / "maison" / "Downloads").mkdir()
lances = []
maj.lancer_installeur = lambda f: (lances.append(f), True)[1]
res = maj.chercher()
verifier(res["etat"] == "verifiee" and res["fichier"][0] == "terminagotchi-installeur.exe", "le jeu installé sous Windows demande l'installeur")
(texte, quitter), _ = silence(maj.installer, lambda q: "oui" if "Installer la version" in q else "non")
garde = TMP / "maison" / "Downloads" / "terminagotchi-installeur-0.1.6.exe"
verifier(garde.is_file() and sha(garde) == sha(EXE) and not lances and not quitter and str(garde) in texte,
         "l'installeur vérifié est rangé dans Téléchargements ; sans accord, il n'est PAS lancé")
(texte, quitter), _ = silence(maj.installer, lambda q: "oui")
verifier(lances == [garde] and quitter and "L'installeur s'ouvre" in texte, "avec accord : il est lancé et le jeu se ferme")
PAGES[maj.URL_FICHIER.format(version="0.1.6", nom=EXE.name)] = b"MZ" + os.urandom(4000)
garde.unlink()
lances.clear()
(texte, quitter), _ = silence(maj.installer, lambda q: "oui")
verifier(not lances and not garde.exists() and not quitter, "installeur abîmé en route : refusé, jamais lancé")

# ---------------------------------------------------------------- 7. les outils
titre("7. Les outils de la fabrication (outils/maj/)")
FAUX_DEPOT = TMP / "faux_depot"
for f in ("pc/tg/maj_cle.py", "app/src/maj/java/fr/terminagotchi/MajCle.kt"):
    (FAUX_DEPOT / f).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(RACINE / f, FAUX_DEPOT / f)
    t0 = (FAUX_DEPOT / f).read_text(encoding="utf-8")
    (FAUX_DEPOT / f).write_text(re.sub(r'CLE_PUBLIQUE = "[^"]*"', 'CLE_PUBLIQUE = ""', t0), encoding="utf-8")
env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
env.pop("TGT_UPDATE_KEY", None)
r = subprocess.run([sys.executable, str(RACINE / "outils/maj/creer_cle.py"), "--racine", str(FAUX_DEPOT)], capture_output=True, text=True, env=env)
cles = re.findall(r"^    ([A-Za-z0-9+/]{43}=)$", r.stdout, re.M)
verifier(r.returncode == 0 and len(cles) == 2 and "TGT_UPDATE_KEY" in r.stdout, "creer_cle.py : une clé publique et une clé privée affichées")
publique, privee = cles if len(cles) == 2 else ("", "")
ecrites = [re.search(r'CLE_PUBLIQUE = "([^"]*)"', (FAUX_DEPOT / f).read_text(encoding="utf-8")).group(1)
           for f in ("pc/tg/maj_cle.py", "app/src/maj/java/fr/terminagotchi/MajCle.kt")]
verifier(ecrites == [publique, publique] and base64.b64encode(signature.cle_publique(base64.b64decode(privee))).decode() == publique,
         "la clé publique est écrite dans les deux fichiers (PC et Android), et va bien avec la clé privée")
partout = b"".join(p.read_bytes() for p in FAUX_DEPOT.rglob("*") if p.is_file())
verifier(privee.encode() not in partout and base64.b64decode(privee) not in partout, "la clé privée n'est écrite dans AUCUN fichier")
r2 = subprocess.run([sys.executable, str(RACINE / "outils/maj/creer_cle.py"), "--racine", str(FAUX_DEPOT)], capture_output=True, text=True, env=env)
verifier(r2.returncode != 0 and "déjà" in (r2.stdout + r2.stderr) and
         re.search(r'CLE_PUBLIQUE = "([^"]*)"', (FAUX_DEPOT / "pc/tg/maj_cle.py").read_text(encoding="utf-8")).group(1) == publique,
         "relancé : refuse d'écraser la clé (il faut --remplacer)")
# poser_cle_publique.py : la fabrication calcule la clé publique depuis le secret (le propriétaire n'a que le secret à créer)
POSER = str(RACINE / "outils/maj/poser_cle_publique.py")


def depot_vide(nom):
    d = TMP / nom
    for f in ("pc/tg/maj_cle.py", "app/src/maj/java/fr/terminagotchi/MajCle.kt"):
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        (d / f).write_text(re.sub(r'CLE_PUBLIQUE = "[^"]*"', 'CLE_PUBLIQUE = ""', (RACINE / f).read_text(encoding="utf-8")), encoding="utf-8")
    return d


def cles_de(d):
    return [re.search(r'CLE_PUBLIQUE = "([^"]*)"', (d / f).read_text(encoding="utf-8")).group(1)
            for f in ("pc/tg/maj_cle.py", "app/src/maj/java/fr/terminagotchi/MajCle.kt")]


def poser(d, secret):
    e = dict(env)
    if secret is not None:
        e["TGT_UPDATE_KEY"] = secret
    return subprocess.run([sys.executable, POSER, "--racine", str(d)], capture_output=True, text=True, env=e)


d = depot_vide("pose_absent")
r1, r2 = poser(d, None), poser(d, "  \n")
verifier(r1.returncode == 0 and r2.returncode == 0 and cles_de(d) == ["", ""] and "laissée vide" in r1.stdout,
         "poser_cle_publique.py SANS secret (absent ou vide) : rien d'écrit, clé vide, la fabrication continue")
graine_p = os.urandom(32)
attendue = base64.b64encode(signature.cle_publique(graine_p)).decode()
b64 = base64.b64encode(graine_p).decode()
d = depot_vide("pose_bon")
r = poser(d, b64 + "\n")
verifier(r.returncode == 0 and cles_de(d) == [attendue, attendue] and attendue in r.stdout and b64 not in r.stdout + r.stderr,
         "secret valide : la même clé publique que signature.cle_publique, écrite dans les deux fichiers et affichée ; le secret jamais")
d = depot_vide("pose_espaces")
r = poser(d, "\n  " + b64[:20] + " \n" + b64[20:] + "\r\n\t")
verifier(r.returncode == 0 and cles_de(d) == [attendue, attendue], "espaces et retours à la ligne en trop (copier-coller) : tolérés")
r = poser(d, b64)
verifier(r.returncode == 0 and cles_de(d) == [attendue, attendue], "relancé avec le même secret : rien ne change")
r = poser(d, base64.b64encode(os.urandom(32)).decode())
verifier(r.returncode != 0 and cles_de(d) == [attendue, attendue] and "ne va pas" in r.stderr,
         "une clé publique déjà écrite qui ne va pas avec le secret : échec, rien de changé")
mauvais_ok = True
for mauvais in (base64.b64encode(os.urandom(31)).decode(), base64.b64encode(os.urandom(33)).decode(), "Faux-Secret-Du-Test-42",
                b64[:-1], "é" * 44, base64.urlsafe_b64encode(b"\xff" * 32).decode()):
    d = depot_vide("pose_mauvais")
    r = poser(d, mauvais)
    mauvais_ok = mauvais_ok and r.returncode != 0 and cles_de(d) == ["", ""] and mauvais not in r.stdout + r.stderr \
        and "mal formé" in r.stderr and "openssl rand -base64 32" in r.stderr
    shutil.rmtree(d)
verifier(mauvais_ok, "secret mal formé (31 ou 33 octets, pas du base64, tronqué, base64 « url ») : ÉCHEC clair, rien d'écrit, valeur jamais affichée")
if shutil.which("openssl"):
    sortie = subprocess.run(["openssl", "rand", "-base64", "32"], capture_output=True, text=True).stdout
    d = depot_vide("pose_openssl")
    r = poser(d, sortie)
    k = base64.b64encode(signature.cle_publique(base64.b64decode(sortie.strip()))).decode()
    verifier(len(sortie.strip()) == 44 and sortie.strip().endswith("=") and r.returncode == 0 and cles_de(d) == [k, k],
             "la ligne de `openssl rand -base64 32` (44 caractères, avec « = ») est acceptée telle quelle")
else:
    print("  (openssl absent : essai de `openssl rand -base64 32` sauté)")

# l'étape de la fabrication, simulée : clé posée depuis le secret, puis manifeste signé, accepté par un jeu qui a cette clé
d = depot_vide("pose_fabrication")
poser(d, b64)
cle_jeu = cles_de(d)[0]
r = subprocess.run([sys.executable, str(RACINE / "outils/maj/signer.py"), "--version", "0.1.90", "--sortie", str(TMP / "dist_f"), str(NOUVEAU)],
                   capture_output=True, text=True, env=dict(env, TGT_UPDATE_KEY=" " + b64 + "\n"))
octets_f = (TMP / "dist_f" / "maj.json").read_bytes()
sig_f = (TMP / "dist_f" / "maj.json.sig").read_text() if (TMP / "dist_f" / "maj.json.sig").is_file() else ""
verifier(r.returncode == 0 and maj.decider("0.1.5", octets_f, sig_f, cle_jeu, "pyz")["etat"] == "verifiee" and b64 not in r.stdout + r.stderr,
         "fabrication simulée (graine jetable) : clé posée depuis le secret, manifeste signé, accepté par le jeu")

SORTIE = TMP / "dist"
cmd = [sys.executable, str(RACINE / "outils/maj/signer.py"), "--version", "0.1.77", "--sortie", str(SORTIE), str(NOUVEAU), str(EXE)]
r = subprocess.run(cmd, capture_output=True, text=True, env=env)
m = json.loads((SORTIE / "maj.json").read_text(encoding="utf-8")) if (SORTIE / "maj.json").is_file() else {}
verifier(r.returncode == 0 and not (SORTIE / "maj.json.sig").exists() and "SANS signature" in r.stdout
         and m.get("version") == "0.1.77" and [f["nom"] for f in m.get("fichiers", [])] == ["terminagotchi.pyz", "terminagotchi-installeur.exe"]
         and m["fichiers"][0]["sha256"] == sha(NOUVEAU) and m["fichiers"][0]["taille"] == NOUVEAU.stat().st_size,
         "signer.py SANS secret : maj.json (version, noms, tailles, empreintes), pas de signature, et la fabrication continue")
r = subprocess.run(cmd, capture_output=True, text=True, env=dict(env, TGT_UPDATE_KEY=privee))
octets = (SORTIE / "maj.json").read_bytes()
s64 = (SORTIE / "maj.json.sig").read_text() if (SORTIE / "maj.json.sig").is_file() else ""
verifier(r.returncode == 0 and maj_signature.verifier_b64(publique, octets, s64) and not maj_signature.verifier_b64(publique, octets + b" ", s64),
         "signer.py AVEC le secret : maj.json.sig, que la clé publique vérifie")
verifier(privee not in r.stdout + r.stderr, "… sans jamais afficher le secret")
d = maj.decider("0.1.5", octets, s64, publique, "pyz")
verifier(d["etat"] == "verifiee" and d["version"] == "0.1.77", "… et le jeu accepte ce manifeste signé")
r = subprocess.run(cmd, capture_output=True, text=True, env=dict(env, TGT_UPDATE_KEY="Faux-Secret-Du-Test-42"))
verifier(r.returncode != 0 and not (SORTIE / "maj.json.sig").exists() and "Faux-Secret" not in r.stdout + r.stderr
         and "n'est pas une clé valide" in r.stdout + r.stderr,
         "secret mal écrit : erreur claire, pas de signature, le secret n'est pas répété")
import signer  # noqa: E402
maj_cle_signer = sys.modules["tg.maj_cle"]
garde_cle, maj_cle_signer.CLE_PUBLIQUE = maj_cle_signer.CLE_PUBLIQUE, base64.b64encode(signature.cle_publique(AUTRE)).decode()
os.environ["TGT_UPDATE_KEY"] = privee
argv, sys.argv = sys.argv, cmd[1:]
arret = None
try:
    silence(signer.main)
except SystemExit as e:
    arret = str(e)
sys.argv = argv
os.environ.pop("TGT_UPDATE_KEY")
maj_cle_signer.CLE_PUBLIQUE = garde_cle
verifier(arret is not None and "ne correspond pas" in arret and not (SORTIE / "maj.json.sig").exists(),
         "secret qui ne va pas avec la clé publique du dépôt : la fabrication s'arrête (rien de signé)")
refus = 0
for mauvais in (["--version", "0.1.x", str(NOUVEAU)], ["--version", "0.1.8", str(TMP / "nom avec espace.pyz")]):
    if len(mauvais) == 3 and "espace" in mauvais[2]:
        Path(mauvais[2]).write_bytes(b"x")
    rr = subprocess.run([sys.executable, str(RACINE / "outils/maj/signer.py"), "--sortie", str(TMP / "dist2")] + mauvais, capture_output=True, text=True, env=env)
    refus += rr.returncode != 0
verifier(refus == 2, "version mal écrite ou nom de fichier bizarre : refusés à la fabrication")
copie = TMP / "copie_outils"
shutil.copytree(RACINE / "outils", copie / "outils")
(copie / "pc" / "tg").mkdir(parents=True)
shutil.copy(RACINE / "pc/tg/maj_version.py", copie / "pc/tg/maj_version.py")
r = subprocess.run([sys.executable, str(copie / "outils/maj/poser_version.py"), "0.1.88"], capture_output=True, text=True, env=env)
pose = (copie / "pc/tg/maj_version.py").read_text(encoding="utf-8")
verifier(r.returncode == 0 and 'VERSION = "0.1.88"' in pose and 'CANAL = "stable"' in pose, "poser_version.py écrit la version et le canal « stable »")
r = subprocess.run([sys.executable, str(copie / "outils/maj/poser_version.py"), "essai-12"], capture_output=True, text=True, env=env)
verifier(r.returncode != 0, "… et refuse une version mal écrite")

# ---------------------------------------------------------------- 8. le dépôt
titre("8. Le dépôt")
kt = (RACINE / "app/src/maj/java/fr/terminagotchi/MajCle.kt").read_text(encoding="utf-8")
py = (RACINE / "pc/tg/maj_cle.py").read_text(encoding="utf-8")
k1, k2 = re.search(r'CLE_PUBLIQUE = "([^"]*)"', kt).group(1), re.search(r'CLE_PUBLIQUE = "([^"]*)"', py).group(1)
verifier(k1 == k2, f"la même clé publique pour le PC et Android ({'vide : pas encore de clé' if not k1 else 'présente'})")
flux = (RACINE / ".github/workflows/apk.yml").read_text(encoding="utf-8")
verifier("secrets.TGT_UPDATE_KEY" in flux and flux.count("TGT_UPDATE_KEY") >= 1 and "outils/maj/signer.py" in flux
         and "outils/maj/poser_version.py" in flux and "-Pcanal=stable" in flux
         and flux.count("outils/maj/poser_cle_publique.py") == 3
         and flux.index("poser_cle_publique.py") < flux.index("gradle assembleRelease")
         and "pull_request" not in flux,
         "la fabrication (jamais pour une pull request) pose la clé publique depuis le secret TGT_UPDATE_KEY avant de compiler, "
         "pose la version, fabrique le manifeste")
suspects = []
for p in list((RACINE / "outils" / "maj").rglob("*")) + [RACINE / "pc/tg/maj.py", RACINE / "pc/tg/maj_cle.py", RACINE / ".github/workflows/apk.yml"]:
    if p.is_file() and re.search(r"BEGIN [A-Z ]*PRIVATE KEY", p.read_text(encoding="utf-8", errors="replace")):
        suspects.append(p.name)
verifier(not suspects, "aucune clé privée dans les fichiers de la mise à jour")
stub = (RACINE / "app/src/sansmaj/java/fr/terminagotchi/Maj.kt").read_text(encoding="utf-8")
gradle = (RACINE / "app/build.gradle.kts").read_text(encoding="utf-8")
manifeste_principal = (RACINE / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
verifier("DISPONIBLE = false" in stub and "URL(" not in stub and "REQUEST_INSTALL_PACKAGES" not in manifeste_principal
         and "!fdroid &&" in gradle and "src/sansmaj/java" in gradle,
         "F-Droid et essais : ni code de mise à jour, ni permission d'installer (app/src/sansmaj)")
verifier(not CONNEXIONS, f"aucune vraie connexion tentée de tout le test {CONNEXIONS[:2]}")

shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{ok} ✔  {ko} ✖")
sys.exit(1 if ko else 0)

"""La mise à jour depuis le jeu (`tg maj`), sur PC : le fichier .pyz et l'installeur Windows.

LA PROMESSE DU JEU RESTE VRAIE : le jeu se joue hors ligne et n'envoie rien. La recherche des nouvelles versions est
COUPÉE PAR DÉFAUT. Le jeu la propose une seule fois (« Chercher les nouvelles versions du jeu sur internet ? Rien
d'autre n'est envoyé. »), on la règle ensuite avec `tg maj on` / `tg maj off` (ou ⚙ Options), et `tg maj chercher`
regarde tout de suite. Pendant une séance de classe (classe.py) : jamais de connexion.

Ce qui part sur internet quand on a dit oui : une simple lecture de la page publique des versions du projet
(https://github.com/grecdel/terminagotchi/releases), sans compte, sans identifiant, sans rien de la partie ; l'en-tête
« User-Agent » dit seulement « terminagotchi-maj ». Une fois par jour au plus, en fond, 4 secondes au plus ; sans
réseau, le jeu ne dit rien et ne ralentit pas.

Comment une nouvelle version est acceptée :
  1. la fabrication (GitHub) publie à côté des fichiers un petit manifeste, maj.json (la version, et pour chaque fichier
     son nom, sa taille et son empreinte SHA-256), et sa signature Ed25519, maj.json.sig, faite avec une clé privée
     qui n'existe que dans un secret GitHub (TGT_UPDATE_KEY) ;
  2. le jeu vérifie la signature avec la clé PUBLIQUE embarquée (maj_cle.py), puis que la version est STRICTEMENT plus
     récente que la sienne (jamais de retour vers une vieille version, même signée) ;
  3. il télécharge le fichier, vérifie sa taille et son empreinte, et seulement alors l'installe.
Tant que la clé publique est vide (pas encore de clé), ou si le manifeste n'est pas signé, RIEN n'est installé : le
jeu dit seulement « nouvelle version disponible » avec l'adresse de la page de téléchargement.

Les trois formes du jeu sur PC (forme()) :
  - « pyz »     : le fichier terminagotchi.pyz. La nouvelle version est téléchargée à côté, vérifiée, essayée
                  (`verifier`, dans un dossier temporaire), puis mise à la place d'un seul geste (os.replace) ;
                  l'ancienne reste à côté en « .ancien » : `tg maj retour` la remet, et elle revient toute seule si la
                  nouvelle plante à son premier lancement. Si le dossier n'est pas modifiable, le fichier vérifié est
                  gardé dans ~/.terminagotchi/maj/ et le jeu dit où il est ;
  - « windows » : le jeu installé par terminagotchi-installeur.exe. Le nouvel installeur vérifié est téléchargé, et
                  le jeu propose de le lancer (il remplace le jeu, jamais la créature) ;
  - « source »  : le jeu lancé depuis le code (ou une version d'essai) : pas de mise à jour intégrée.

Ses réglages sont à l'ordinateur, pas à une partie : ~/.terminagotchi/maj.json. Tests : pc/outils/test_maj.py.
"""
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

from . import core, maj_cle, maj_signature, maj_version
from .langue import t

DEPOT = "grecdel/terminagotchi"
PROJET = "terminagotchi"
PAGE = "https://github.com/" + DEPOT + "/releases/latest"
URL_MANIFESTE = "https://github.com/" + DEPOT + "/releases/latest/download/maj.json"
URL_FICHIER = "https://github.com/" + DEPOT + "/releases/download/v{version}/{nom}"
AGENT = "terminagotchi-maj"                   # rien de personnel : ni système, ni version, ni identifiant
DELAI = 4                                     # secondes, pour le manifeste et sa signature
DELAI_FICHIER = 30                            # secondes sans rien recevoir pendant un téléchargement
MAX_MANIFESTE = 64 * 1024
MAX_FICHIER = 400 * 1024 * 1024
INTERVALLE = 24 * 3600                        # une recherche automatique par jour au plus
NOMS = {"pyz": "terminagotchi.pyz", "windows": "terminagotchi-installeur.exe", "android": "terminagotchi.apk"}
VERSION_RE = re.compile(r"[0-9]{1,6}(\.[0-9]{1,9}){1,3}")
NOM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,80}")
SHA_RE = re.compile(r"[0-9a-f]{64}")
ETAT = "maj.json"
_verrou = threading.RLock()               # le fil de la recherche en fond écrit aussi les réglages


# ---------------------------------------------------------------- la logique pure (mêmes règles que MajLogique.kt)
def version_tuple(v):
    """« 0.1.123 » → (0, 1, 123) ; tout ce qui n'est pas une suite de nombres séparés par des points → None."""
    if not isinstance(v, str) or not VERSION_RE.fullmatch(v):
        return None
    return tuple(int(x) for x in v.split("."))


def plus_recente(a, b):
    """a est-elle STRICTEMENT plus récente que b ? (faux au moindre doute)"""
    ta, tb = version_tuple(a), version_tuple(b)
    if ta is None or tb is None:
        return False
    n = max(len(ta), len(tb))
    return ta + (0,) * (n - len(ta)) > tb + (0,) * (n - len(tb))


def lire_manifeste(octets):
    """Le manifeste (octets de maj.json) → {"version", "fichiers": {nom: (taille, sha256)}} ou None s'il est mal fait."""
    try:
        if len(octets) > MAX_MANIFESTE:
            return None
        m = json.loads(octets.decode("utf-8"))
        if not isinstance(m, dict) or type(m.get("format")) is not int or m["format"] != 1 or m.get("projet") != PROJET or m.get("canal") != "stable":
            return None
        if version_tuple(m.get("version")) is None or not isinstance(m.get("fichiers"), list):
            return None
        fichiers = {}
        for f in m["fichiers"]:
            nom, taille, sha = f.get("nom"), f.get("taille"), f.get("sha256")
            if not (isinstance(nom, str) and NOM_RE.fullmatch(nom) and type(taille) is int and 0 < taille <= MAX_FICHIER
                    and isinstance(sha, str) and SHA_RE.fullmatch(sha)) or nom in fichiers:
                return None
            fichiers[nom] = (taille, sha)
        return {"version": m["version"], "fichiers": fichiers}
    except Exception:                           # noqa: BLE001 — au moindre doute : illisible
        return None


def decider(courante, manifeste, signature, cle, forme_):
    """Que faire d'un manifeste reçu ? Renvoie {"etat": …, "version": …, "fichier": (nom, taille, sha256) | None}.

      « illisible » : manifeste mal fait, ou version du jeu inconnue ;
      « refusee »   : une clé est embarquée et la signature présentée est FAUSSE (manifeste falsifié) : on ne dit rien
                      de son contenu, on n'installe rien ;
      « a_jour »    : la version publiée n'est pas strictement plus récente (jamais de retour en arrière) ;
      « lien »      : plus récente, mais pas vérifiable (pas de clé embarquée, ou pas de signature publiée, ou pas de
                      fichier pour cette forme du jeu) : on montre seulement l'adresse de la page ;
      « verifiee »  : plus récente ET signature bonne : le fichier nommé peut être téléchargé puis installé.
    `signature` : le texte de maj.json.sig (base64) ou None ; `cle` : la clé publique embarquée (base64) ou "".
    """
    rien = {"etat": "illisible", "version": None, "fichier": None}
    if version_tuple(courante) is None or not isinstance(manifeste, (bytes, bytearray)):
        return rien
    signe = False
    if cle and signature:
        if not maj_signature.verifier_b64(cle, bytes(manifeste), signature):
            return dict(rien, etat="refusee")
        signe = True
    m = lire_manifeste(bytes(manifeste))
    if m is None:
        return rien
    if not plus_recente(m["version"], courante):
        return {"etat": "a_jour", "version": m["version"], "fichier": None}
    nom = NOMS.get(forme_)
    if signe and nom in m["fichiers"]:
        return {"etat": "verifiee", "version": m["version"], "fichier": (nom,) + m["fichiers"][nom]}
    return {"etat": "lien", "version": m["version"], "fichier": None}


# ---------------------------------------------------------------- ce jeu-ci
def archive():
    """Le fichier .pyz qui fait tourner le jeu, ou None (jeu lancé depuis le code source)."""
    a = getattr(__loader__, "archive", None)
    return Path(a) if a and os.path.isfile(a) else None


def forme():
    a = archive()
    if a is None:
        return "source"
    if os.name == "nt" and (a.parent / "unins000.exe").is_file() and (a.parent / "python" / "python.exe").is_file():
        return "windows"
    return "pyz"


def version():
    return maj_version.VERSION if version_tuple(maj_version.VERSION) else ""


def disponible():
    """Ce jeu sait-il se mettre à jour ? (une version stable fabriquée par GitHub, pas le code source ni un essai)"""
    return bool(version()) and maj_version.CANAL == "stable" and forme() != "source"


def _fichier_etat():
    return core.SAVE_DIR / ETAT


def lire_etat():
    try:
        e = json.loads(_fichier_etat().read_text(encoding="utf-8"))
        return e if isinstance(e, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_etat(e):
    try:
        f = _fichier_etat()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + f".tmp{os.getpid()}")
        tmp.write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass


def regler(**champs):
    with _verrou:
        e = lire_etat()
        e.update(champs)
        ecrire_etat(e)
        return e


def en_classe():
    try:
        from . import classe
        return bool(classe.actif_sur_disque())
    except Exception:                           # noqa: BLE001
        return False


def active():
    """La recherche automatique : seulement si quelqu'un a dit oui, et jamais pendant une séance de classe."""
    return disponible() and lire_etat().get("active") is True and not en_classe()


# ---------------------------------------------------------------- internet (seulement ici)
def _ouvrir(url, delai):
    import urllib.request

    class _HttpsSeulement(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if not newurl.lower().startswith("https://"):
                return None
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    if not url.lower().startswith("https://"):
        raise OSError("https seulement")
    ouvreur = urllib.request.build_opener(_HttpsSeulement)
    return ouvreur.open(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"}), timeout=delai)


def _lire(url, maxi, delai=DELAI):
    """Les octets d'une petite page (ou None : pas de réseau, page absente, trop grosse)."""
    try:
        with _ouvrir(url, delai) as r:
            o = r.read(maxi + 1)
        return o if len(o) <= maxi else None
    except Exception:                           # noqa: BLE001 — hors ligne, 404, proxy… : silence
        return None


def chercher(noter=True):
    """Regarde la dernière version publiée. Renvoie le résultat de decider(), ou {"etat": "hors_ligne"}.
    Ne lève jamais d'erreur, n'affiche rien."""
    if not disponible():
        return {"etat": "indisponible", "version": None, "fichier": None}
    if en_classe():
        return {"etat": "classe", "version": None, "fichier": None}
    manifeste = _lire(URL_MANIFESTE, MAX_MANIFESTE)
    if manifeste is None:
        r = {"etat": "hors_ligne", "version": None, "fichier": None}
    else:
        sig = _lire(URL_MANIFESTE + ".sig", 512) if maj_cle.CLE_PUBLIQUE else None
        r = decider(version(), manifeste, sig.decode("ascii", "replace") if sig else None, maj_cle.CLE_PUBLIQUE, forme())
    if noter:
        champs = {"derniere": int(time.time())}
        if r["etat"] in ("verifiee", "lien"):
            champs["connue"] = r["version"]
        elif r["etat"] == "a_jour":
            champs["connue"] = ""
        regler(**champs)
    return r


def chercher_en_fond(attendre=1.0):
    """Au lancement du jeu : une recherche par jour au plus, dans un fil à part (4 s au plus, jamais d'attente longue)."""
    if not active() or time.time() - lire_etat().get("derniere", 0) < INTERVALLE:
        return
    regler(derniere=int(time.time()))           # même sans réponse : pas de nouvelle tentative avant demain
    fil = threading.Thread(target=lambda: chercher(), daemon=True)
    fil.start()
    fil.join(attendre)


def telecharger(res, dossier, suivre=None):
    """Télécharge le fichier d'un résultat « verifiee » dans `dossier` et vérifie taille + SHA-256.
    Renvoie le chemin du fichier vérifié, ou None (rien n'est gardé si quoi que ce soit cloche)."""
    import hashlib
    if res.get("etat") != "verifiee" or not res.get("fichier"):
        return None
    nom, taille, sha = res["fichier"]
    dossier = Path(dossier)
    partiel = dossier / (nom + ".partiel")
    final = dossier / (nom + ".nouveau")
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        h, recu = hashlib.sha256(), 0
        with _ouvrir(URL_FICHIER.format(version=res["version"], nom=nom), DELAI_FICHIER) as r, open(partiel, "wb") as f:
            while True:
                bloc = r.read(256 * 1024)
                if not bloc:
                    break
                recu += len(bloc)
                if recu > taille:               # plus gros qu'annoncé : on arrête tout de suite
                    raise ValueError("trop gros")
                h.update(bloc)
                f.write(bloc)
                if suivre:
                    suivre(recu, taille)
        if recu != taille or h.hexdigest() != sha:
            raise ValueError("empreinte")
        os.replace(partiel, final)
        return final
    except Exception:                           # noqa: BLE001
        try:
            partiel.unlink()
        except OSError:
            pass
        return None


# ---------------------------------------------------------------- installer (le .pyz)
def _version_de(pyz):
    """La version écrite DANS une archive .pyz (tg/maj_version.py), ou ""."""
    import zipfile
    try:
        with zipfile.ZipFile(pyz) as z:
            texte = z.read("tg/maj_version.py").decode("utf-8")
        m = re.search(r'^VERSION = "([^"]*)"', texte, re.M)
        return m.group(1) if m else ""
    except Exception:                           # noqa: BLE001
        return ""


def _demarre(pyz):
    """La nouvelle archive démarre-t-elle ? `verifier`, dans un dossier personnel temporaire (la vraie sauvegarde
    n'est pas touchée)."""
    import subprocess
    import tempfile
    try:
        with tempfile.TemporaryDirectory(prefix="tg_maj_") as tmp:
            env = dict(os.environ, HOME=tmp, USERPROFILE=tmp, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
            p = subprocess.run([sys.executable, str(pyz), "verifier"], env=env, cwd=tmp, timeout=90,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return p.returncode == 0
    except Exception:                           # noqa: BLE001
        return False


def _modifiable(a):
    return os.access(a, os.W_OK) and os.access(a.parent, os.W_OK)


def installer_pyz(res, suivre=None):
    """Télécharge, vérifie, essaie puis met en place la nouvelle archive. Renvoie (code, détail) :
    ("installee", chemin de l'ancienne) · ("gardee", chemin du fichier vérifié) · ("echec", None)."""
    import shutil
    a = archive()
    if a is None or res.get("etat") != "verifiee":
        return "echec", None
    sur_place = _modifiable(a)
    nouveau = telecharger(res, a.parent if sur_place else core.SAVE_DIR / "maj", suivre)
    if nouveau is None:
        return "echec", None
    # ce qui a été téléchargé est bien la version annoncée, et elle démarre
    if _version_de(nouveau) != res["version"] or not _demarre(nouveau):
        try:
            nouveau.unlink()
        except OSError:
            pass
        return "echec", None
    if not sur_place:
        garde = nouveau.with_name(f"terminagotchi-{res['version']}.pyz")
        try:
            os.replace(nouveau, garde)
        except OSError:
            garde = nouveau
        return "gardee", garde
    ancien = a.with_name(a.name + ".ancien")
    try:
        copie = a.with_name(a.name + ".ancien.partiel")
        shutil.copy2(a, copie)                  # l'ancienne version reste à côté (retour arrière)
        os.replace(copie, ancien)
        try:
            os.chmod(nouveau, os.stat(a).st_mode & 0o7777)
        except OSError:
            pass
        os.replace(nouveau, a)                  # d'un seul geste : jamais un jeu à moitié écrit
    except OSError:
        garde = core.SAVE_DIR / "maj" / f"terminagotchi-{res['version']}.pyz"
        try:
            garde.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(nouveau), str(garde))
            return "gardee", garde
        except OSError:
            return "echec", None
    regler(essai={"version": res["version"], "depuis": version(), "ancien": str(ancien), "quand": int(time.time())},
           connue="")
    return "installee", ancien


def retour(automatique=False):
    """Remet l'ancienne version gardée en « .ancien ». Renvoie sa version ("?" si inconnue) ou None s'il n'y en a pas."""
    a = archive()
    if a is None:
        return None
    ancien = a.with_name(a.name + ".ancien")
    if not ancien.is_file() or not _modifiable(a):
        return None
    v = _version_de(ancien) or "?"
    try:
        os.replace(ancien, a)
    except OSError:
        return None
    with _verrou:
        e = lire_etat()
        e.pop("essai", None)
        e["ignoree"] = version()                # la version qu'on vient de quitter n'est plus proposée toute seule
        e["connue"] = ""
        ecrire_etat(e)
    return v


def confirmer_demarrage():
    """Le jeu est allé au bout d'un lancement : la nouvelle version est adoptée (appelé à la fin de app._main)."""
    try:
        if not _fichier_etat().exists():
            return
        with _verrou:
            e = lire_etat()
            if isinstance(e.get("essai"), dict) and e["essai"].get("version") == version():
                e.pop("essai")
                ecrire_etat(e)
    except Exception:                           # noqa: BLE001
        pass


def apres_plantage():
    """Le jeu vient de planter (app.main). Si c'est une version tout juste installée, jamais confirmée, l'ancienne
    revient. Renvoie le message à dire, ou ""."""
    try:
        if not _fichier_etat().exists():
            return ""
        essai = lire_etat().get("essai")
        if isinstance(essai, dict) and essai.get("version") == version() and retour(automatique=True):
            return t("ui.maj.retour.auto")
    except Exception:                           # noqa: BLE001
        pass
    return ""


# ---------------------------------------------------------------- installer (Windows : le nouvel installeur)
def dossier_telechargements():
    d = Path.home() / "Downloads"
    return d if d.is_dir() and os.access(d, os.W_OK) else core.SAVE_DIR / "maj"


def installeur_windows(res, suivre=None):
    """Télécharge et vérifie le nouvel installeur. Renvoie son chemin (…\\terminagotchi-installeur-0.1.N.exe) ou None."""
    f = telecharger(res, dossier_telechargements(), suivre)
    if f is None:
        return None
    final = f.with_name(f"terminagotchi-installeur-{res['version']}.exe")
    try:
        os.replace(f, final)
    except OSError:
        return None
    return final


def lancer_installeur(fichier):
    try:
        os.startfile(str(fichier))              # noqa: S606 — le fichier vient d'être vérifié (taille, SHA-256, signature)
        return True
    except (OSError, AttributeError):
        return False


# ---------------------------------------------------------------- ce que la personne voit
def _oui(reponse):
    from . import langue
    mots = langue.brut("part.oui") or ["oui", "o"]
    return (reponse or "").strip().lower() in [m.lower() for m in mots] + ["oui", "yes", "y", "o"]


def _etat_texte():
    return t("ui.reg.oui") if lire_etat().get("active") is True else t("ui.reg.non")


def ligne_reglage():
    """La ligne du menu ⚙ Options."""
    connue = lire_etat().get("connue") or ""
    plus = "  " + t("ui.maj.nouvelle", version=connue) if connue and plus_recente(connue, version()) else ""
    return t("ui.maj.reg", etat=_etat_texte()) + plus


def texte_resultat(r):
    """Le résultat d'une recherche, en clair."""
    e = r.get("etat")
    if e == "indisponible":
        return t("ui.maj.indisponible")
    if e == "classe":
        return t("ui.maj.classe")
    if e == "hors_ligne":
        return t("ui.maj.hors_ligne")
    if e in ("refusee", "illisible"):
        return t("ui.maj.refusee")
    if e == "a_jour":
        return t("ui.maj.a_jour", version=version())
    lignes = [t("ui.maj.nouvelle", version=r["version"])]
    if e == "lien":
        lignes.append(t("ui.maj.lien", lien=PAGE))
    else:
        lignes.append(t("ui.maj.installer.cmd", cmd="`tg maj installer`"))
    return "\n".join(lignes)


def ecran():
    lignes = ["🆕 " + t("ui.maj.titre")]
    if not disponible():
        return "\n".join(lignes + [t("ui.maj.indisponible"), t("ui.maj.lien", lien=PAGE)])
    lignes.append(t("ui.maj.version", version=version()))
    lignes.append(ligne_reglage())
    if en_classe():
        lignes.append(t("ui.maj.classe"))
    lignes.append(t("ui.maj.aide"))
    return "\n".join(lignes)


def _progres(recu, taille):
    if sys.stdout.isatty():
        print(f"\r  {100 * recu // max(1, taille):3d} %", end="", flush=True)


def installer(demander=None, res=None):
    """`tg maj installer` : cherche, demande, télécharge, vérifie, installe. Renvoie (message, il faut quitter le jeu)."""
    res = res or chercher()
    if res["etat"] != "verifiee":
        return texte_resultat(res), False
    if demander is not None:
        print(t("ui.maj.nouvelle", version=res["version"]))
        if not _oui(demander(t("ui.maj.installer.question", version=res["version"]) + " " + t("part.oui_non") + " ")):
            return t("ui.maj.plus_tard"), False
    print(t("ui.maj.telecharge", version=res["version"]))
    if forme() == "windows":
        f = installeur_windows(res, _progres)
        print()
        if f is None:
            return t("ui.maj.echec"), False
        print(t("ui.maj.verifiee"))
        if demander is not None and _oui(demander(t("ui.maj.windows", fichier=str(f)) + " " + t("part.oui_non") + " ")) \
                and lancer_installeur(f):
            return t("ui.maj.windows.lance"), True
        return t("ui.maj.gardee", fichier=str(f)), False
    code, detail = installer_pyz(res, _progres)
    print()
    if code == "installee":
        return t("ui.maj.verifiee") + "\n" + t("ui.maj.installee", version=res["version"], ancien=str(detail)), True
    if code == "gardee":
        return t("ui.maj.verifiee") + "\n" + t("ui.maj.gardee", fichier=str(detail)), False
    return t("ui.maj.echec"), False


def commande(args, demander=None):
    """tg maj [on|off|chercher|installer|retour]. Renvoie (texte, il faut quitter le jeu)."""
    quoi = (args[0].lower() if args else "")
    if quoi in ("on", "oui", "off", "non"):
        if not disponible():
            return t("ui.maj.indisponible") + "\n" + t("ui.maj.lien", lien=PAGE), False
        on = quoi in ("on", "oui")
        regler(active=on, demande=True)
        return t("ui.maj.on" if on else "ui.maj.off"), False
    if quoi in ("chercher", "cherche", "check", "maintenant"):
        return texte_resultat(chercher()), False
    if quoi in ("installer", "installe", "install"):
        if demander is None and sys.stdin.isatty():
            demander = input
        return installer(demander)
    if quoi in ("retour", "ancien", "rollback"):
        v = retour()
        return (t("ui.maj.retour.ok", version=v), True) if v else (t("ui.maj.retour.rien"), False)
    return ecran(), False


def menu(clav):
    """⚙ Options › Mises à jour (app.menu_options)."""
    from .plateforme import clear
    msg = ""
    while True:
        clear()
        print(" " + ecran().replace("\n", "\n ") + "\n")
        if not disponible():
            clav.demander(" ")
            return ""
        print(" 1. " + t("ui.maj.reg", etat=_etat_texte()) + "\n 2. " + t("ui.maj.bouton.chercher")
              + "\n 3. " + t("ui.maj.bouton.installer"))
        if msg:
            print("\n " + msg.replace("\n", "\n "))
        r = clav.demander("\n " + t("app.choix") + " ").strip()
        if not r:
            return ""
        if r == "1":
            msg, _ = commande(["off" if lire_etat().get("active") is True else "on"])
        elif r == "2":
            msg, _ = commande(["chercher"])
        elif r == "3":
            msg, quitter = installer(clav.demander)
            if quitter:
                print(" " + msg.replace("\n", "\n "))
                raise SystemExit(0)


def au_lancement(demander=input):
    """Au lancement du jeu par une vraie personne (app._main, avant le menu des parties) :
      - la question, UNE seule fois, quand une créature a déjà éclos (jamais pendant l'intro ni en classe) ;
      - si la recherche est permise : la nouvelle version déjà connue est annoncée (une fois par version), et une
        recherche part en fond (une par jour au plus).
    Ne lève jamais d'erreur ; sans réseau, ne dit rien."""
    try:
        if not disponible() or en_classe():
            return
        e = lire_etat()
        if not e.get("demande"):
            from . import intro
            st = core.load()
            if st is None or not intro.eclos(st):
                return
            print("\n " + t("ui.maj.question") + "\n " + t("ui.maj.question.detail"))
            on = _oui(demander(" " + t("part.oui_non") + " "))
            regler(active=on, demande=True)
            print(" " + t("ui.maj.on" if on else "ui.maj.off") + "\n")
            if not on:
                return
        if not active():
            return
        chercher_en_fond()
        e = lire_etat()
        connue = e.get("connue") or ""
        if connue and plus_recente(connue, version()) and connue not in (e.get("vue"), e.get("ignoree")):
            res = chercher()                    # la version est toujours là ? (sinon : silence)
            if res["etat"] not in ("verifiee", "lien") or res["version"] in (e.get("vue"), e.get("ignoree")):
                return
            regler(vue=res["version"])          # annoncée une fois par version ; ensuite : ⚙ Options ou `tg maj`
            if res["etat"] == "lien":
                print("\n " + texte_resultat(res).replace("\n", "\n ") + "\n")
                time.sleep(2)
                return
            print()
            msg, quitter = installer(demander, res)
            print(" " + msg.replace("\n", "\n ") + "\n")
            if quitter:
                raise SystemExit(0)
            time.sleep(1.5)
    except (KeyboardInterrupt, EOFError):
        return
    except SystemExit:
        raise
    except Exception:                           # noqa: BLE001 — la mise à jour ne doit jamais empêcher de jouer
        try:
            from . import sur
            sur.noter_trace()
        except Exception:                       # noqa: BLE001
            pass

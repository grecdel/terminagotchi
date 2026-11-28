# La mise à jour depuis le jeu — outils de la fabrication

Le jeu sait chercher sa nouvelle version et l'installer (Android, `.pyz`, Windows). Cette recherche est **coupée par
défaut** : le jeu la propose une fois, et « rien d'autre n'est envoyé » (voir `pc/tg/maj.py`).

## Comment ça marche

1. À chaque envoi sur `main`, la fabrication (`.github/workflows/apk.yml`) publie une version `v0.1.N` avec
   `terminagotchi.apk`, `terminagotchi.pyz`, `terminagotchi-installeur.exe`, puis (tâche `manifeste`) deux petits
   fichiers :
   - `maj.json` : la version et, pour chaque fichier, son nom, sa taille et son empreinte SHA-256 ;
   - `maj.json.sig` : la signature Ed25519 de `maj.json`, faite avec la clé privée du secret GitHub `TGT_UPDATE_KEY`.
2. Le jeu lit `https://github.com/grecdel/terminagotchi/releases/latest/download/maj.json`, vérifie la signature avec
   la clé **publique** qu'il embarque, n'accepte qu'une version **strictement plus récente**, télécharge le fichier,
   vérifie sa taille et son empreinte, puis l'installe.
3. Sans secret `TGT_UPDATE_KEY`, la fabrication continue : `maj.json` est publié sans signature, et les jeux montrent
   seulement « nouvelle version disponible » avec le lien. Même chose tant que la clé publique du dépôt est vide.

Pourquoi une signature à part ? La clé qui signe l'APK (`app/terminagotchi.keystore`) est publique dans le dépôt,
avec son mot de passe : elle ne prouve rien. Seule la clé Ed25519, gardée en secret, prouve qu'un fichier vient bien
de la fabrication du projet.

## Les outils

| Fichier | Rôle |
|---|---|
| `poser_cle_publique.py` | à la fabrication : calcule la clé publique depuis le secret et l'écrit dans le jeu |
| `creer_cle.py` | crée la paire de clés : affiche la clé privée **une fois** (à coller dans le secret), écrit la clé publique dans `pc/tg/maj_cle.py` et `app/src/maj/java/fr/terminagotchi/MajCle.kt` |
| `signer.py` | fabrique `maj.json` et, si `TGT_UPDATE_KEY` est là, `maj.json.sig` |
| `poser_version.py` | écrit le numéro de version dans le jeu PC avant de faire le `.pyz` |
| `signature.py` | la signature Ed25519 en Python seul (jamais embarqué dans le jeu, qui ne sait que vérifier) |

## Mettre la clé en place (une fois)

Le plus simple : créer seulement le secret GitHub `TGT_UPDATE_KEY` avec la ligne donnée par
`openssl rand -base64 32` (marche à suivre pas à pas : README, « Mettre à jour »). À chaque fabrication,
`poser_cle_publique.py` en déduit la clé publique, l'affiche dans le journal (elle doit rester la même d'une fois à
l'autre) et l'écrit dans le jeu avant de compiler l'APK stable, le `.pyz` et l'installeur Windows (jamais committée).
Secret absent : clé vide, lien seulement. Secret mal formé : la fabrication s'arrête, sans afficher la valeur.

Autre possibilité : `python3 outils/maj/creer_cle.py` (affiche la clé privée une fois, écrit la clé publique dans le
dépôt, à committer).

Ni la version F-Droid, ni les essais, ni le jeu lancé depuis le code ne reçoivent la clé : seule `apk.yml` (envois sur
`main`, jamais les pull requests) lit le secret.

## Ce qui n'a pas de mise à jour intégrée

- la version **F-Droid** (`gradle assembleRelease -Ppublication=fdroid`) : F-Droid s'en occupe ; le code de mise à
  jour, la permission d'installer et le fournisseur de fichiers ne sont pas dans cet APK (`app/src/sansmaj/`) ;
- les **versions d'essai** et le jeu lancé depuis le **code source** ;
- pendant une **séance de classe** : aucune connexion.

Tests : `python3 pc/outils/test_maj.py` (Python) et `tests/jvm/Maj.kt` (Kotlin, mêmes vecteurs : `donnees/maj/vecteurs.json`).

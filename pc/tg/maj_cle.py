"""La clé PUBLIQUE qui vérifie les mises à jour (Ed25519, 32 octets en base64). Elle peut être lue par tout le monde.

Vide = pas encore de clé : le jeu n'installe alors RIEN tout seul, il montre seulement le lien vers la page de
téléchargement (maj.py). Ce fichier est écrit par `python3 outils/maj/creer_cle.py` (la clé privée, elle, n'est jamais
dans le dépôt : seulement dans le secret GitHub TGT_UPDATE_KEY). La même clé est dans l'appli Android
(app/src/maj/java/fr/terminagotchi/MajCle.kt) : pc/outils/test_maj.py vérifie que les deux sont identiques.
"""
CLE_PUBLIQUE = ""

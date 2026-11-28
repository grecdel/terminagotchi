package fr.terminagotchi

/**
 * La clé PUBLIQUE qui vérifie les mises à jour (Ed25519, 32 octets en base64). Elle peut être lue par tout le monde.
 * Vide = pas encore de clé : l'appli n'installe alors RIEN, elle montre seulement le lien vers la page de téléchargement.
 * Écrit par `python3 outils/maj/creer_cle.py` ; la même clé est dans pc/tg/maj_cle.py (pc/outils/test_maj.py vérifie
 * que les deux sont identiques). La clé privée n'est jamais dans le dépôt : seulement dans le secret GitHub TGT_UPDATE_KEY.
 */
object MajCle {
    const val CLE_PUBLIQUE = ""
}

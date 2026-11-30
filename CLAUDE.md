# Terminagotchi — mémoire du projet pour Claude Code

Ce fichier est lu automatiquement par Claude Code au démarrage. Le projet a d'abord été conçu dans claude.ai
(jusqu'en novembre 2026), puis repris ici.

## Le projet
Jeu libre et gratuit (dès 7 ans) : une créature se nourrit des **vraies commandes** tapées dans le terminal ; on apprend
le terminal du premier `ls` jusqu'aux réseaux, à la cybersécurité, à la cryptographie et à l'IA. Histoire :
« L'éveil du Terminaworld » (la Racine `/` au centre, le monde s'éclaircit biome par biome). Ambition : devenir une
référence, y compris en classe (mode classe 100 % local `tg classe`). Dépôt **public**.

## Où est quoi
- `pc/` : le jeu sur PC (Python 3, lancer `python3 pc`, commande `tg` ; textes traduits dans `pc/tg/langues/xx.json`,
  le français est la référence). Paquet `terminagotchi-essai.pyz` ; installeur Windows dans `installeur/`.
- `app/` : l'application Android (Gradle/Kotlin ; widget + terminal).
- `site/` : le site du recensement terminagotchi.com (Cloudflare : `wrangler.toml`, `schema.sql`, `migrations/`).
- `docs/` : `programme.md`, `plan_de_bataille.md`, `verification_finale.md`, artbook, maquettes, œuf physique,
  simulations, classe. `tests/` : anti-triche, audits d'écrans, scénarios. `fdroid/`, `fastlane/` : publication.
- Mises à jour signées : la fabrication calcule la clé publique depuis le secret GitHub `TGT_UPDATE_KEY`.

## Décisions du propriétaire (ne pas changer sans son accord)
- Règles de `CONTRIBUTING.md` : rien à acheter, pas de publicité, **pas de crypto ni de NFT** (la blockchain est
  seulement expliquée techniquement, dans la Crypte), pas d'accessoires cosmétiques sur les créatures, jamais punitif.
- **Un seul terminal Linux virtuel** (celui du jeu) sur tous les supports, y compris Windows (pas de PowerShell, pas de WSL).
  Tout est virtualisé : rien ne doit toucher la vraie machine (appels, SMS, navigateur : virtuels).
- Jouable **hors ligne**, même avec le compte et l'anti-triche. Compte sur le site créé par un parent.
- Œuf de départ tiré au hasard ; dressage = créer un lien (vraies commandes en temps limité, le lexique est permis) ;
  évolutions selon les commandes et la façon de nourrir, pas selon le nombre de jours ; rareté par individu.
- Chaque commande expliquée en version enfant puis adulte, commandes à taper en vert ; jargon introduit progressivement.
- Interface : rester simple comme un vrai terminal, zone de saisie bien visible ; tout paramétrable (notifications, thèmes).
- Licences : **GPL v3+** pour le code, **CC BY-NC-SA** pour les images, mascotte du site tous droits réservés.
- Sons : refaire les cris et l'ambiance avec **Pulse**, l'outil de sons du propriétaire (dépôt `grecdel/Live-Coding-`).
- Avancer dans l'ordre pour sortir des versions viables tôt ; l'œuf physique et le cyberdeck viennent en dernier.

## État des branches (30 nov. 2026)
`vitrine` (41 commits), `captures` et `site-info` (1 commit chacune) ne sont pas encore dans `main` : demander au
propriétaire s'il faut les intégrer ou les abandonner.

## Le propriétaire
- Répondre **toujours en français**, avec des mots simples, sans jargon.
- Il **ne programme pas** : il supervise. Expliquer ce qui a été fait et ce qu'il va voir, montrer des captures quand c'est visuel.
- PC sous **Linux Fedora** (navigateur Brave) et téléphone **Android** ; il lance souvent Claude Code depuis son téléphone.
- Une conversation (session) par projet.

## Règles de travail
- Branche principale : **`main`**. Une session qui travaille sur une autre branche intègre son travail dans `main`
  quand il est fini et vérifié, pour que la branche principale reste à jour.
- Auteur des commits : `grecdel <grecdel@users.noreply.github.com>`.
- **Aucun secret** (jeton, mot de passe, clé privée) dans le code, le dépôt, les journaux ou la conversation ;
  ne jamais demander au propriétaire de coller un secret dans la conversation.
- Vérifier soi-même (tests, captures) avant de dire qu'une chose marche ; dire franchement ce qui n'a pas pu être essayé.
- Mettre à jour ce fichier quand une décision du propriétaire change le projet.

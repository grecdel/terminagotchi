# AGENTS.md — Termina (dépôt terminagotchi)

**Entrée de reprise Android** — Lire [PROGRESSION.md](PROGRESSION.md) puis travailler dans `p130/source` sur `handoff/latest`. Les commandes historiques de la racine ne ciblent pas ce candidat.

Aventure éducative pixel art de culture numérique, destinée notamment aux enfants. Le projet reste libre/gratuit, hors ligne, sans publicité/achats ni mécanismes punitifs ; compte facultatif créé par parent, classe locale. Conserver l'Arbre-Racine, les illustrations de référence et le premier parcours pédagogique. Lire `CLAUDE.md`, `CONTRIBUTING.md`, `docs/programme.md`, `docs/plan_de_bataille.md` et les documents ciblés. L'ancienne consigne de fusion automatique dans main est remplacée par validation explicite et travail sur branche/candidat privé.

## Reprise au 28 décembre 2026 — état vérifiable dans Git
- Dernière base publique constatée `main` : `e01f54a4eaaac3ee5c395248b964af452fc044b6`. Le jeu dispose d'une implémentation PC, d'une Android et d'un site distinct. Les versions d'essai sont séparées de la distribution stable.
- Des vérifications de candidats et sauvegardes sont menées séparément. Récupérer auprès de l'intégrateur le dernier candidat de test, sa source exacte et les preuves ; ne pas prétendre que le SHA public ou la version historique du README est la version actuelle testée. Les accès et détails de sécurité des audits privés ne vont pas dans le dépôt public.
- P0 : isolation et permissions du terminal enfant ; pérennité de l'identité de signature ; sauvegardes atomiques, récupération après coupure et migrations sans perte ; vérifier autorisation des entrées Android et préparer cible Play sans déploiement. P1 : cohérence de la pédagogie et parcours, saisie, accessibilité, écran étroit, rotation ; P2 : contenus et distribution lorsque le parcours est validé. Une compilation ou un émulateur ne constituent pas une validation physique.
- Ne pas désinstaller l'application ni remplacer ses données/signature pour contourner une incompatibilité ; utiliser une copie de données de test et une stratégie de migration validée. Pas de publication, notamment sur main, avant décision spécifique.

## Contrats de conception et sécurité
- Un terminal Linux virtuel, sur PC et Android ; les commandes dans le jeu ne doivent pas agir sur la machine, ouvrir de vraies applications, envoyer de SMS ou communiquer sans consentement. Les tests de fidélité aux sorties réelles s'exécutent uniquement dans un environnement contrôlé jetable, hors compte utilisateur. Pas d'accès aux secrets, fichiers externes ou réseau par le terminal éducatif. Tester les tentatives de sortie de périmètre sans exploiter de système tiers.
- Traductions coordonnées depuis le français, vocabulaire progressif, commande verte, explications enfant/adulte, feedback non punitif. Conserver les références pixel art et les droits des ressources (code GPL v3+, images CC BY-NC-SA, mascotte du site tous droits réservés selon `CLAUDE.md`).
- Privilégier les méthodes `audit-projets`, `gameplay-qa`, `audit-interface`, tests natifs Python/Kotlin et visuels Android ; son original Pulse si approprié, sans dépendance inutile au réseau. Inspecter le manifeste, les permissions et le comportement de la version effectivement assemblée.

## Repères et tests présents sur la base
`pc/` Python ; `app/` Android Kotlin/Gradle ; `donnees/` programme ; `tests/` parcours et anti-triche ; `site/` Cloudflare et migrations, isoler les essais de la production. `fdroid/`, `fastlane/` préparation de distribution.
Sur environnement isolé sans secrets ni données privées, les points d'entrée documentés incluent :
```sh
python3 pc
python3 pc/outils/test_terminal.py
python3 pc/outils/test_atelier.py
python3 pc/outils/test_maj.py
gradle assembleRelease --no-daemon
```
Gradle 8.9/JDK17 dans CI ; vérifier prérequis locaux et profil d'identité distinct avant build/installation. Les workflows `apk.yml`, `apk-essai.yml`, `site.yml` peuvent publier : ne pas les lancer. Les tests site utilisent `cd site && node --no-warnings test/test.mjs`, `test/tirage.mjs` et `test/migrations.mjs` localement uniquement (sans données distantes ni action réelle). Voir `tests/audit_ecrans.sh` pour un émulateur correctement configuré ; tester aussi sur appareil Android réel, clavier, accessibilité, rotation et hors ligne. Ces commandes sont des repères lus, non exécutés pendant cette passation.

## Méthode de travail (pour tout agent)
1. Lire ce fichier avant toute modification, puis `README.md`, `CLAUDE.md` et les notes ciblées. Les décisions ultérieures validées et consignées ici priment sur les anciennes notes contradictoires. Vérifier `git status --short`, la branche, le SHA (`git rev-parse HEAD`), la cible et les changements en cours ; ne pas effacer le travail d'autrui. Comparer avec le dernier candidat testable, pas seulement avec main. Utiliser une branche/copie de travail dédiée, sans fusion ou publication automatique.
2. Cadrer en quelques lignes : problème observable, résultat attendu, contraintes, hypothèses et critères vérifiables. Classer P0 (bloquant, sécurité/données), P1 (qualité/usage), P2 (extension). Étudier les options avant une refonte et demander la validation humaine pour changements de règle, DA ou décisions produit importantes.
3. Équipe selon la taille du chantier : pilote/intégrateur unique ; spécialistes logique/données, interface/DA, performance et QA ; relecture indépendante, tests sur des copies ou périmètres non concurrents. Un seul intégrateur assemble les changements et tient ce fichier à jour. Pas de doublons ni de tâches sans résultat exploitable.
4. Reproduire le défaut sur le candidat réel ; écrire le test de non-régression avant correction lorsque possible ; modifier au minimum, mesurer avant/après, tester et vérifier l'entrée utilisateur réelle. Ne pas masquer les problèmes, supprimer arbitrairement un test, ou confondre résultat simulé, émulateur, navigateur et appareil physique.
5. Contexte compact : lire d'abord l'index, les décisions et les fichiers utiles ; `git diff`, `rg`/ripgrep, ast-grep ou carte de symboles Aider si disponibles et utiles. Vérifier le code réel et les symboles avant modification. Ne pas charger systématiquement tout l'historique, les binaires ou tous les journaux.
6. Livraison : un seul candidat de validation à jour (même entrée privée ou même canal d'essai), référencé par SHA, version interne et empreinte de l'artefact. Après intégration, vérifier sur le candidat assemblé : démarrage, parcours critique, nouveaux comportements/rendus, sauvegarde, redémarrage, retour arrière. Fournir captures comparables (même cadrage, échelle, appareil) ou preuve de test. L'artefact ne vaut pas déploiement ; ne jamais annoncer un ancien candidat comme nouveau. Aucun changement de main, lancement de CI de publication, mise en production, achat, compte, ni publication Play Store sans accord spécifique.
7. À chaque fin de lot : compléter la section « Passation » avec date UTC, SHA de base et SHA source testé, branche, fichiers modifiés, commandes exactes et résultats, candidat effectivement accessible et empreinte (si pertinent), limites/échec, prochain P0/P1/P2 et décision attendue. Si aucun changement, conserver l'état précédent et dater la vérification. Maintenir les preuves et les états séparément des promesses. Ne pas créer un nouveau checkpoint pour cacher une intégration manquante. Les journaux détaillés restent dans les notes existantes ou le dossier de contrôle. Ne publier ni secrets, données personnelles, accès privés ni preuves confidentielles dans le dépôt.

## Outils et skills : sélectionner, pas empiler
- `gstack-workflows` : cadrage, revue de plan, design, revue de code, build-check, QA, sécurité, CI, préparation de livraison et passation.
- `matt-pocock-skills` : diagnostic, TDD, architecture/domaine, refactorisation, prototype, specs/tickets et handoff.
- `karpathy-guidelines` : hypothèses explicites, solution simple, changements chirurgicaux, critères de réussite.
- `conception-jeux-protegee`, `audit-projets`, `audit-interface`, `gameplay-qa`, `optimisation-moteur` : choisir selon la tâche et le moteur. `audit-3d` et `animation-3d` uniquement lorsqu'une véritable scène/animation 3D le justifie.
- `sound-design-toolkit` si besoin : Openverse (sons non musicaux, licence vérifiée), Clipwing Real SFX pour placement temporel (vérifier licence et accès), Earshot pour bruitage original. Musique originale/licenciée uniquement, pas de recréation de musique protégée. Ne jamais présenter ces outils comme des dépendances installées du logiciel : ces noms sont des méthodes/skills d'agents, disponibles selon l'environnement. Aucun téléchargement, permission ou installation systématique ; vérifier version, provenance, coût et gain mesurable, et préférer les outils natifs.

## 12 critères de contrôle (adapter à la tranche)
1. Vision, périmètre, DA et décisions validées.
2. Architecture, modularité, contrats et dette technique.
3. Build reproductible, versions, dépendances et licences.
4. Gameplay/pédagogie, règles, progression et cohérence.
5. UI/UX, lisibilité, parcours, gestes et rotation.
6. Rendu, animation, échelle et style.
7. Audio, accessibilité et localisation.
8. Fiabilité des données, sauvegarde/reprise, migrations, export et retour arrière.
9. Sécurité, permissions, vie privée, hors ligne et absence d'effets externes inattendus.
10. Performance, ressources, démarrage et fluidité sur cibles réelles.
11. QA : cas limites, non-régression, tests déterministes et validation humaine.
12. Livrable, preuve, distribution autorisée et passation. Pour chaque critère : état vérifié / reste à vérifier / non applicable justifié ; ne pas inventer de résultats.

## Format de passation à maintenir
```text
Date UTC :
Branche / base SHA / source SHA :
Candidat réellement testé (version / hash) :
Changements :
Tests (commandes + résultats + environnement) :
Limites / décisions attendues :
Prochaine étape (P0 / P1 / P2) :
```

## Direction d'animation — prévisualisation à quatre pistes (à appliquer, pas encore validée)

Inspiration méthodologique : [reel dryxio.us](https://www.instagram.com/reel/DhNtgN-vbmn/). Adaptation au jeu éducatif Termina, sans installation du skill du créateur ni reproduction revendiquée de son procédé exact.

- **Mouvement** : gestes courts, prévisibles et adaptés à l'âge (anticipation, accélération/freinage progressifs, inertie, chevauchement/prolongement du mouvement et contacts). Expression par le pixel art, sans animation arbitraire, sans bloquer la commande ou l'étape suivante.
- **Lumière** : hiérarchiser l'information utile (commande, résultat, indice, créature) par contrastes lisibles et respect de la DA ; pas de flash, d'effet distrayant ni d'information uniquement codée par couleur.
- **Caméra/cadrage** : cadrer pour garder visibles la saisie et le retour éducatif, préserver la continuité et le contrôle de navigation du joueur. Pas de mouvement imposé nuisible ; réduire/supprimer les transitions lorsque le mouvement réduit est demandé.
- **Son** : signaux brefs originaux ou sous licence vérifiée, déclenchés par le vrai résultat ou contact (sans révéler une réponse), option silence/volume ; aucune indication essentielle par le seul son. Pas de musique protégée reconstruite. Ne pas prétendre avoir écouté lorsqu'on n'a inspecté que des données.

Prévisualiser dans les moteurs/interface natifs PC et Android, sans nouvelle dépendance : quatre pistes coordonnées sur une ligne commune, déclencheur/état, temps ou image pour les captures, fin et interruption, checkpoints et contraintes de lisibilité/coût. En jeu, synchroniser par événements réels de la commande et de sa réponse, non par délai filmé ; préserver les résultats pédagogiques, le clavier et l'accessibilité. Comparer avant/après même cadrage, éclairage, échelle et cadence ; séparer validation visuelle, tests logiciels, mesures de réactivité, essai Android réel, accessibilité et écoute effective. Aucun résultat visuel, auditif ou matériel n'est déclaré acquis. Préserver la DA pixel art, le hors ligne et le terminal virtuel.

## Revue de spécifications et redline visuelle — méthode pilote (non encore appliquée ni validée)

### Spécifications à fort impact
Pour une fonctionnalité majeure, une règle importante ou un changement d'architecture, adapter le principe [Elephant-Goldfish](https://github.com/google/elephant-goldfish-model) (Google, Apache-2.0) :
- Un auteur-intégrateur garde le contexte et rédige une spécification versionnée : besoin, périmètre, invariants, contraintes, alternatives, cas limites, critères d'acceptation et références aux fichiers/commits exacts.
- Deux ou trois relecteurs indépendants, chacun avec un contexte réellement neuf : uniquement la spécification, ses sources exactes et son angle de revue, sans conclusions des autres ni historique de l'auteur. Expliquer si cette indépendance n'est pas possible ; ne pas inventer une validation ou multiplier les relectures mécaniquement.
- Chaque défaut remonte avec preuve vérifiable (fichier/ligne, règle ou cas reproductible), gravité, conséquence et critère d'acceptation proposé. L'intégrateur réconcilie contradictions et doublons ; le propriétaire tranche les vrais arbitrages. Figer la version retenue, revoir les points bloquants, puis implémenter/tester.
- Pas de cérémonial supplémentaire pour une petite correction évidente : diagnostic ciblé, test de non-régression et relecture normale suffisent. Ne pas installer le système natif ni imposer un nombre fixe de dix agents.

### Redline UI à partir de captures réelles
Méthode inspirée de [Unslop](https://github.com/heydamir/unslop), Damir Sokolovsky (CC BY 4.0), adaptée au projet. D'abord préciser l'identité visuelle et le parcours, puis annoter les zones génériques, ambiguës ou inutilisables sur des captures du candidat (même scène, cadrage, échelle, écran, état). Examiner disposition/espacements, typographie, couleurs, libellés, icônes, mouvement, contraste et accessibilité tactile/clavier selon plateforme. Pour chaque anomalie : priorité, raison concrète, correction proposée et test d'acceptation visuel/fonctionnel. Comparer les retouches au même point de vue. Ne pas uniformiser les jeux en une interface moderne générique, ne pas introduire de service payant ou de plugin natif. Ces inspirations constituent des méthodes d'équipe documentées, pas des dépendances installées.

**Application à Termina :** relectures distinctes du modèle pédagogique et de la justesse des commandes, de l'isolation du terminal et des données, puis de la lisibilité enfant/accessibilité et du parcours PC/Android. Comparer la même étape, le même terminal, l'état du clavier et la taille d'écran. Préserver la DA pixel art, la saisie claire, les explications graduées et la sécurité adaptée aux enfants ; aucune animation distrayante, aucun nouveau service réseau ni interface générique imposée.

## Vidéos et cinématiques pré-rendues — méthode de montage pilote

Adaptation du [guide de workflow cinématique](https://github.com/cth9191/cpp-motion-guide/blob/main/WORKFLOW.md), présenté par chase.h.ai. Ce processus ne concerne que les trailers, cinématiques et vidéos pré-rendues, pas les états de jeu ni les interactions :
1. Établir la liste des plans : intention, cadrage, mouvement, raccord, durée, nombre de trames au fps cible, piste sonore et continuité.
2. Prévisualiser les mouvements et le montage en rough animation/graybox hors ligne, puis valider séparément la direction artistique et les ressources visuelles. Assembler un premier montage en basse résolution avant le rendu final.
3. Corriger le seul plan défectueux lorsque c'est possible ; remplacer ce segment localement avec FFmpeg et conserver les autres plans inchangés. Vérifier les raccords, le fps, la durée exacte, la continuité et la synchronisation audio, les droits des ressources et le rendu HD final. Regarder et écouter le résultat si possible ; déclarer clairement les tests non effectués.
Méthode documentée, pas encore appliquée ni validée ici. Pas d'installation du kit d'origine, de dépendance supplémentaire du jeu, de changement de main ni de publication.

**Application à Termina :** préserver le pixel art officiel, la lisibilité et le rythme pédagogique. Éviter les coupes, flashs ou effets qui distraient de l'apprentissage. Les vidéos ne remplacent pas le terminal interactif, l'accessibilité des leçons ni le test de progression réel.

## Passation du 29 décembre 2026 UTC

Branche handoff/latest, base 1b1403738db32471d72113e956947414f7f45dd5, source récupérable f3e5bff872c213472a7f6ee9606e952fda209373. P1.30 reste le seul essai livré. Instantané Android, ressources, références de test et contrôles restaurés dans p130. Voir [PROGRESSION.md](PROGRESSION.md) pour les empreintes, commandes et résultats à froid. Aucun essai physique effectué. Prochain P0 sur appareil isolé, reprise et isolation du terminal. Décision de signature et migration en attente.

Après chaque amélioration autonome testée, actualiser la passation, committer et pousser sans fusion dans main. Vérifier la branche distante et le point d’essai privé avant toute annonce de livraison. Un défaut indépendant ne doit pas retarder une tranche qui satisfait ses propres contrôles. Ne jamais publier les accès privés.

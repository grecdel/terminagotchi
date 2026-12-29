# Termina · Reprise Android P1.30

**29 décembre 2026 UTC · branche handoff/latest** — Ouvrir **p130/source/play** pour le candidat Android. Les répertoires app, pc et site à la racine appartiennent à la base historique. Ne pas lancer sa distribution. Voir [AGENTS.md](AGENTS.md) avant toute modification.

## Reprendre avec Git et Python 3.10 ou supérieur

Une copie neuve suffit pour ces contrôles hors ligne après récupération. Conserver les fins de lignes LF. Pour retrouver P1.30 après une évolution de la branche, sélectionner le commit source ci-dessous dans une copie séparée.

```bash
git clone --branch handoff/latest --single-branch --filter=blob:none --sparse https://github.com/grecdel/terminagotchi.git termina-reprise
cd termina-reprise
git sparse-checkout set p130
git status --short
git rev-parse HEAD HEAD:p130/source
set -eu
cd p130
sha256sum --quiet -c preuves/SOURCE.sha256
cd ..
git apply --reverse --check --directory=p130/source p130/preuves/identite.patch
cd p130/source
python3 -B play/test_play.py
python3 -B tests/jvm/bilan_p129.py --test-p128
```

- Base documentaire 1b1403738db32471d72113e956947414f7f45dd5, base historique main e01f54a4eaaac3ee5c395248b964af452fc044b6.
- P1.29 locale 96e73c06c84a791ba1d449ffcd51ae675818331d puis cinq adaptations Play d’identité et de contrôle pour P1.30. La base locale est un repère d’origine. Pour une révision récupérable utiliser **f3e5bff872c213472a7f6ee9606e952fda209373**, arbre Git p130/source **a7bd9441ed68e50f25e0681d6591af1318899d9c**.
- [Manifeste des 4 535 fichiers](p130/preuves/SOURCE.sha256) et [diff d’identité réversible](p130/preuves/identite.patch). Les 32 fichiers de comparaison p12 à p128 sont des entrées de tests. Le journal P1.28 est réduit aux lignes utiles du jeu fictif et son empreinte de référence dans p128/bilan.json est ajustée. Les originaux et journaux privés restent archivés. Aucun changement dans les 4 535 fichiers source.
- Source archivée Termina-P130-Source-Android.zip, SHA-256 e4975d1fec6d14a5931e394f923dec26df6c4d44721e072aecd1ec2f6301b8de.

## Essai disponible et limites

Point d’essai unique pour le propriétaire dans [ses fichiers privés](https://chatgpt.com/library), rechercher **Termina-P130-Essai.apk** ou ouvrir le lien direct du fil Termina. Aucun APK hébergé ici. Paquet fr.terminagotchi.essai.p130, 0.1.91-play-test-p130 (91), Android 8 ou supérieur. SHA-256 **936c7355f8b39b656c119f97f6c47d7b961c4d21f7117f940b6731a2e5cbbf62**. AAB de contrôle Termina-P130-Essai.aab, SHA-256 f535bcbff2432b12e311f8c969819d306687925e1e732ef29e6cea654943a0de.

Conserver l’installation, les données et la signature. La clé d’essai supprimée empêche de reproduire une mise à jour signée identique. Ne pas réexécuter sign_test.py. Un téléchargement existant ne se met pas à jour seul.

**Rejoué sur l’arbre de reprise** — 4 535 sommes correctes, patch réversible, 13 tests du manifeste, 1 témoin positif et 69 négatifs, 4 262 ressources identiques à l’APK. **Preuves antérieures** — 165/165 leçons FR et EN après rechargement sur JVM avec doublures, variante facultative t4 refusée. Aucun nouveau build, test émulateur, essai physique, TalkBack ou validation enfant dans cette reprise.

## Banc Android pour une évolution autorisée

Dans p130/source en copie isolée, JDK 17, Gradle 8.11.1, AGP 8.10.1, Kotlin 2.2.21, SDK 36, build-tools 35.0.0 et cache Gradle préinstallé. Vérifier les variantes avant tout assemblage. Le contrôle sans paquet est `gradle --offline -p play lintEssai`. Pour un futur candidat distinct uniquement, `gradle --offline -p play assembleEssai` produit une sortie non signée. Aucune commande de publication.

Pour le banc JVM, préparer kotlinc et kotlin 1.9.24 dans PATH, ANDROID_HOME, JSON_JAR (org.json 20240303) et STDLIB_JAR (kotlin-stdlib 2.2.21), chemins absolus. Exécuter sous Bash depuis p130/source après compilation des classes essai. N’utiliser que des profils fictifs. Les cinq contrôles puis les deux parcours ci-dessous restent à relancer sur ce poste.

```bash
set -eu
: "${ANDROID_HOME:?}" "${JSON_JAR:?}" "${STDLIB_JAR:?}"
out=$(mktemp -d)
for test in terminal_enfant entrees_enfant reprise_enfant telephone_enfant intent_terminal
do
  python3 -B "tests/jvm/$test.py" "$JSON_JAR"
done
args=(--classes "$PWD/play/build/tmp/kotlin-classes/essai" --android "$ANDROID_HOME/platforms/android-36/android.jar" --stdlib "$STDLIB_JAR" --json "$JSON_JAR" --assets "$PWD/app/src/main/assets")
python3 -B tests/jvm/inventaire_enfant.py --refus-crypte ../p{125,126,127,128}/inventaire-apres.json --sortie "$out/inventaire-apres" --revision "$(git rev-parse HEAD)" "${args[@]}"
python3 -B tests/jvm/parcours_enfant.py "${args[@]}" > "$out/parcours-final.log" 2>&1
python3 -B tests/jvm/bilan_p129.py --p129 "$out"
```

## Suite et décisions

Aucun développement postérieur à P1.30 identifié dans les archives de cette reprise. La branche apporte le code et ses tests, sans nouvel essai livré. Préserver le pixel art, l’Arbre-Racine, le jeu gratuit hors ligne sans publicité ni achats, la pédagogie non punitive et le terminal fictif. Aucun rattachement au CNED.

1. P0 — Adulte sur Android de test, mode avion, partie fictive, œuf → Nid, erreur puis correction, arrêt et reprise sans gain double. Vérifier absence de permission, de lancement externe et de perte de progression. Valider signature durable et migration séparément avant toute substitution.
2. P1 — Clavier, rotation, TalkBack et texte agrandi en FR et EN. Mesurer mémoire et fluidité sur appareil.
3. P2 — Étendre le contenu après validation du parcours. Voir les méthodes répertoriées dans AGENTS.md, facultatives pour construire le projet.

Pour chaque amélioration autonome validée, tester la non-régression, consigner source et preuves, pousser sur la branche dédiée puis vérifier le SHA distant. Actualiser le seul essai privé dès qu’il est livrable avec une signature et une migration validées. Distinguer explicitement source en cours et version testable. Conserver les liens privés et preuves détaillées hors du dépôt public.

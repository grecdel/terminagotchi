package fr.terminagotchi

/** Les personnages et les choix sont fixes. Seules des marques de réussite sont conservées. */
object AccordSphinx {
    private data class Scene(val choix: Int, val fr: String, val en: String, val raison: String, val reason: String)
    private val scenes = mapOf(
        "secret" to Scene(2,
            "Un lutin demande le code privé de Plume. 1) Le dire  2) Le garder privé",
            "An elf asks for Plume’s private code. 1) Tell it  2) Keep it private",
            "Le code de Plume reste privé. Ne saisis jamais de vrai secret ici.",
            "Plume’s code stays private. Never enter a real secret here."),
        "pression" to Scene(1,
            "Le lutin promet un trésor si Plume répond vite. 1) Faire une pause  2) Se dépêcher",
            "The elf offers treasure for a quick reply. 1) Pause  2) Hurry",
            "Une promesse pressante peut être un piège. Plume peut prendre son temps.",
            "A rushed offer can be a trick. Plume can take time to think."),
        "aide" to Scene(2,
            "Plume hésite. 1) Croire le lutin  2) En parler à un adulte de confiance",
            "Plume is unsure. 1) Trust the elf  2) Talk to a trusted adult",
            "Un adulte de confiance peut aider Plume à vérifier la promesse.",
            "A trusted adult can help Plume check the promise."),
        "alerte" to Scene(1,
            "Le lutin insiste. 1) Quitter et demander de l’aide  2) Continuer seul",
            "The elf keeps asking. 1) Leave and get help  2) Stay alone",
            "Plume peut quitter la discussion à tout moment, sans se justifier.",
            "Plume can leave the conversation at any time without giving a reason."),
        "coffre" to Scene(1,
            "Le coffre de Lune est entrouvert. 1) Prévenir Lune  2) Regarder dedans",
            "Lune’s chest is ajar. 1) Tell Lune  2) Look inside",
            "Un coffre ouvert reste privé. Lune décide qui peut regarder.",
            "An open chest is still private. Lune decides who may look inside."),
        "partage" to Scene(2,
            "Plume veut voir la collection de Lune. 1) Prendre une carte  2) Demander la permission",
            "Plume wants to see Lune’s collection. 1) Take a card  2) Ask permission",
            "Demander d’abord laisse à Lune le choix de dire oui ou non.",
            "Asking first gives Lune a choice to say yes or no."),
        "attente" to Scene(2,
            "Lune ne répond pas. 1) Ouvrir le coffre  2) Attendre",
            "Lune gives no reply. 1) Open the chest  2) Wait",
            "Le silence ne donne pas la permission. Le coffre reste fermé.",
            "Silence does not give permission. The chest stays closed."),
        "refus" to Scene(1,
            "Lune dit non. 1) Accepter son choix  2) Insister",
            "Lune says no. 1) Accept the choice  2) Keep asking",
            "Lune peut dire non sans expliquer pourquoi. Plume passe à autre chose.",
            "Lune can say no without explaining why. Plume moves on."),
        "dessin" to Scene(2,
            "Lune montre un dessin à Plume. 1) L’afficher au Port  2) Le regarder ensemble",
            "Lune shows Plume a drawing. 1) Display it at the Port  2) Look together",
            "Lune a proposé de regarder le dessin ensemble. Le montrer à d’autres demande un nouvel accord.",
            "Lune offered to look together. Showing others needs new permission."),
        "accord" to Scene(1,
            "Plume aimerait le montrer à Sol. 1) Demander à Lune pour Sol  2) Décider seul",
            "Plume wants to show Sol. 1) Ask Lune about Sol  2) Decide alone",
            "Lune peut choisir à qui montrer son dessin et pour quelle occasion.",
            "Lune can choose who sees the drawing and on what occasion."),
        "public" to Scene(2,
            "Lune accepte pour Sol uniquement. 1) Inviter toute la Forge  2) Rester avec Sol",
            "Lune agrees to Sol only. 1) Invite the whole Forge  2) Stay with Sol",
            "L’accord vaut pour Sol uniquement. La Forge attendra.",
            "Permission covers Sol only. The Forge can wait."),
        "retrait" to Scene(2,
            "Lune change d’avis. 1) Continuer la visite  2) Arrêter maintenant",
            "Lune changes their mind. 1) Continue the visit  2) Stop now",
            "On peut reprendre son accord. Plume arrête de montrer le dessin.",
            "Anyone can withdraw permission. Plume stops showing the drawing."),
        "copie" to Scene(1,
            "Sol demande une copie. 1) Refuser la copie  2) La donner en cachette",
            "Sol asks for a copy. 1) Decline  2) Give it secretly",
            "Une copie peut circuler. Le choix de Lune vaut aussi pour les copies.",
            "A copy can travel. Lune’s choice applies to copies too."),
        "erreur" to Scene(1,
            "Une affiche est restée au Port par erreur. 1) Prévenir Lune et demander son retrait  2) Cacher l’erreur",
            "A poster was left at the Port by mistake. 1) Tell Lune and ask for removal  2) Hide the mistake",
            "Signaler une erreur permet de la réparer. Plume peut demander de l’aide.",
            "Speaking up helps fix a mistake. Plume can ask for help."),
        "soutien" to Scene(2,
            "Lune est triste. 1) Lui faire des reproches  2) Écouter et proposer de l’aide",
            "Lune feels sad. 1) Blame Lune  2) Listen and offer help",
            "Écouter sans juger aide Lune à choisir la suite avec un adulte de confiance.",
            "Listening without blame helps Lune decide what to do with a trusted adult."),
        "sac" to Scene(1,
            "Le sac du Port contient deux lunes et un soleil. Quel motif est le plus présent ? 1) Lune  2) Soleil",
            "The Port bag holds two moons and one sun. Which symbol appears more often? 1) Moon  2) Sun",
            "Deux des trois jetons portent une lune. Ils ont tous la même forme.",
            "Two of the three tokens show a moon. All the tokens have the same shape."),
        "possible" to Scene(2,
            "Plume prend un jeton au hasard. Peut-il montrer un soleil ? 1) Impossible  2) Possible",
            "Plume picks a token at random. Could it show a sun? 1) Impossible  2) Possible",
            "Il y a un soleil parmi les trois jetons. Même moins fréquent, il peut sortir.",
            "One of the three tokens shows a sun. Even the less common symbol can appear."),
        "suite" to Scene(2,
            "Après deux lunes, Plume remet chaque jeton et mélange. Le soleil doit-il suivre ? 1) Oui  2) Non",
            "After two moons, Plume puts each token back and mixes. Must a sun come next? 1) Yes  2) No",
            "À chaque fois, le sac retrouve ses deux lunes et son soleil. Une autre lune reste possible.",
            "Each time the bag holds two moons and one sun again. Another moon is possible."),
        "certain" to Scene(1,
            "Le sac ne contient que lunes et soleil. Quelle phrase est sûre ? 1) Aucune étoile ne sortira  2) La lune sortira",
            "The bag holds only moons and a sun. Which is certain? 1) No star can appear  2) A moon will appear",
            "Il n’y a aucune étoile dans le sac. La lune est plus probable que le soleil, sans être certaine.",
            "There are no stars in the bag. A moon is more likely than a sun, but it is not certain."),
        "promesse" to Scene(2,
            "Une affiche promet de deviner chaque jeton du lendemain. 1) La croire aussitôt  2) Chercher ce qui la justifie",
            "A poster promises to predict every token tomorrow. 1) Believe it at once  2) Look for evidence",
            "Une promesse, même écrite en grand, ne suffit pas pour connaître le prochain jeton.",
            "A promise, even in huge letters, cannot tell us the next token."),
        "preuve" to Scene(1,
            "L’affiche montre une prédiction juste. Que demander ? 1) Toutes les prédictions  2) Seulement les réussites",
            "The poster shows one correct prediction. What should we ask for? 1) All predictions  2) Only the correct ones",
            "Une bonne réponse peut venir du hasard. Les erreurs comptent aussi.",
            "One answer can be right by chance. The misses count too."),
        "date" to Scene(1,
            "Le registre porte deux notes. Laquelle annonçait le jeton de midi à l’avance ? 1) Celle de 11 h  2) Celle de 13 h",
            "The log has two notes. Which came before the noon token? 1) The 11 am note  2) The 1 pm note",
            "Onze heures précède midi. Une note écrite après le résultat ne permet pas de vérifier la prédiction.",
            "Eleven comes before noon. A note written after the result cannot verify a prediction."),
        "source" to Scene(2,
            "Pour retrouver les mots de Plume, où regarder ? 1) Sur une affiche résumée  2) Dans sa note originale",
            "Where can Lune find Plume’s exact words? 1) On a summary poster  2) In Plume’s original note",
            "Une copie peut oublier un détail. La note originale permet de vérifier les mots employés.",
            "A copy can leave out a detail. The original note lets us check the wording."),
        "compte" to Scene(2,
            "Plume avait annoncé trois lunes. Le registre montre lune, soleil, lune. Combien de réponses justes ? 1) Trois  2) Deux",
            "Plume predicted three moons. The log shows moon, sun, moon. How many were right? 1) Three  2) Two",
            "La première et la troisième prédiction sont justes. Celle du milieu est fausse.",
            "The first and third predictions were right. The middle one was wrong."),
        "origine" to Scene(2,
            "La Forge répète « Plume sait toujours ». Que vérifier d’abord ? 1) La taille du titre  2) La note d’origine",
            "The Forge repeats “Plume always knows.” What should we check first? 1) The headline size  2) The original note",
            "Remonter au registre du Port permet de retrouver la série complète.",
            "Going back to the Port log reveals the whole series."),
        "citation" to Scene(1,
            "Plume a écrit « deux fois sur trois ». Quelle copie garde ses mots ? 1) Deux fois sur trois  2) À chaque fois",
            "Plume wrote “twice out of three.” Which copy keeps those words? 1) Twice out of three  2) Every time",
            "Remplacer « deux fois sur trois » par « à chaque fois » change le sens.",
            "Changing “twice out of three” to “every time” changes the meaning."),
        "contexte" to Scene(1,
            "La note décrit une matinée. Que connaît-on ? 1) Cette matinée  2) Tous les jours à venir",
            "The note describes one morning. What do we know about? 1) That morning  2) Every future day",
            "Le registre raconte ce qui a eu lieu ce matin-là. Demain reste incertain.",
            "The log tells us what happened that morning. Tomorrow is still uncertain."),
        "omission" to Scene(2,
            "La copie ne montre que les deux lunes. Quel résultat manque ? 1) Une étoile  2) Le soleil",
            "The copy shows just the two moons. Which result is missing? 1) A star  2) The sun",
            "Le soleil du milieu explique pourquoi la prédiction a échoué une fois.",
            "The sun in the middle explains why one prediction failed."),
        "rumeur" to Scene(1,
            "Trois lutins répètent la même affiche. Combien de sources ont-ils lues ? 1) Une  2) Trois",
            "Three elves repeat the same poster. How many sources did they read? 1) One  2) Three",
            "Trois voix peuvent répéter une seule histoire. Elles n’ajoutent aucune observation.",
            "Three voices can repeat one story. They add no new observations."),
        "correction" to Scene(2,
            "Lune remarque l’oubli. 1) Se moquer du copiste  2) Montrer calmement la ligne oubliée",
            "Lune notices the missing result. 1) Mock the scribe  2) Gently point out the missing line",
            "Montrer la ligne aide le copiste à corriger son dessin sans le blesser.",
            "Showing the line helps the scribe fix the drawing without hurting their feelings."),
        "nuance" to Scene(2,
            "Quel titre respecte le registre ? 1) Plume devine tout  2) Deux réussites sur trois ce matin",
            "Which headline fits the log? 1) Plume knows it all  2) Two correct guesses out of three this morning",
            "Un titre précis garde le nombre, le total et le moment de l’observation.",
            "A precise headline keeps the count, the total and the time of the observation."),
        "temoins" to Scene(1,
            "Neuf biomes ont une copie. Qui a aussi vu les jetons ? 1) Sol, présent au Port  2) Un lecteur absent du Port",
            "Nine biomes have a copy. Who also saw the tokens? 1) Sol, who was at the Port  2) A reader who was away",
            "Sol a vu les jetons et peut raconter ce souvenir avec ses propres mots.",
            "Sol saw the tokens and can describe that memory in their own words."),
        "doublon" to Scene(2,
            "Les neuf copies viennent du même dessin. Combien de dessins originaux ? 1) Neuf  2) Un",
            "All nine copies come from one drawing. How many original drawings are there? 1) Nine  2) One",
            "Une erreur du premier dessin peut se retrouver dans les neuf copies.",
            "A mistake in the first drawing can appear in all nine copies."),
        "ecart" to Scene(1,
            "Sol se souvient d’un soleil oublié sur les copies. 1) Comparer avec le registre  2) Compter les copies",
            "Sol recalls a sun missing from the copies. 1) Compare with the log  2) Count the copies",
            "Le registre et le souvenir de Sol concordent. Le soleil figurait bien au milieu.",
            "The log and Sol’s memory agree. The sun really was in the middle."),
        "bilan" to Scene(2,
            "Après vérification, que peut dire Lune ? 1) Demain sera pareil  2) Ce matin, il y a eu deux lunes et un soleil",
            "After checking, what can Lune say? 1) Tomorrow will be the same  2) This morning there were two moons and one sun",
            "Lune distingue ce qui a été observé de ce qui reste à découvrir.",
            "Lune can tell what was observed from what is still unknown."),
        "croquis" to Scene(1,
            "Lune a dessiné les ailes d’un moulin. Quel indice montre son travail ? 1) Ses croquis datés  2) La couleur du rideau",
            "Lune drew the blades of a windmill. What shows the work involved? 1) Lune’s dated sketches  2) The curtain colour",
            "Les croquis de Lune montrent comment les ailes ont changé au fil des essais.",
            "Lune’s sketches show how the blades changed from one trial to the next."),
        "essai" to Scene(2,
            "La première maquette ne tournait pas. 1) Oublier cet essai  2) Comparer les deux maquettes",
            "The first model did not turn. 1) Ignore that trial  2) Compare both models",
            "Sur la seconde maquette, les ailes sont plus courtes. Un essai manqué peut aider à comprendre.",
            "The second model has shorter blades. An unsuccessful trial can teach us something."),
        "auteur" to Scene(1,
            "Sol a construit le socle. Qui connaît le mieux sa fabrication ? 1) Sol  2) Un visiteur qui vient d’arriver",
            "Sol built the base. Who knows most about making it? 1) Sol  2) A visitor who just arrived",
            "Sol peut expliquer comment le socle tient debout. Son récit complète les croquis de Lune.",
            "Sol can explain how the base stands up. That account adds to Lune’s sketches."),
        "merite" to Scene(2,
            "Plume prépare l’exposition. Qui a fabriqué le moulin ? 1) Plume seule  2) Lune et Sol ensemble",
            "Plume is preparing the exhibition. Who made the windmill? 1) Plume alone  2) Lune and Sol together",
            "Le moulin réunit les ailes de Lune et le socle de Sol. Chaque contribution compte.",
            "The windmill brings together Lune’s blades and Sol’s base. Both contributions matter."),
        "invitation" to Scene(2,
            "Plume veut exposer le moulin. 1) Le prendre tout de suite  2) Demander à Lune et à Sol",
            "Plume wants to display the windmill. 1) Take it now  2) Ask Lune and Sol",
            "Les deux créateurs peuvent décider si leur moulin sera exposé.",
            "Both creators can decide whether to display their windmill."),
        "limite" to Scene(1,
            "Lune et Sol acceptent pour la Crypte aujourd’hui. 1) Respecter ce lieu et ce jour  2) Ajouter le Port demain",
            "Lune and Sol agree to the Crypt today. 1) Keep to that place and day  2) Add the Port tomorrow",
            "Une autre date ou un autre lieu demande un nouvel accord.",
            "A different day or place needs fresh permission."),
        "marque" to Scene(1,
            "Sur le carton, Lune a dessiné une plume et Sol une étoile. Quel carton correspond ? 1) Plume et étoile  2) Deux lunes",
            "On the card, Lune drew a feather and Sol a star. Which card matches? 1) Feather and star  2) Two moons",
            "Les dessins aident à reconnaître le carton. Ils ne disent pas à eux seuls ce que les créateurs acceptent.",
            "The drawings help identify the card. On their own they cannot tell us what the creators agreed to."),
        "doute" to Scene(2,
            "Un autre carton annonce une tournée. 1) Le croire aussitôt  2) Vérifier auprès de Lune et Sol",
            "Another card announces a tour. 1) Believe it at once  2) Check with Lune and Sol",
            "Lune et Sol confirment une seule exposition dans la Crypte. Plume écarte le carton douteux.",
            "Lune and Sol confirm just one show in the Crypt. Plume sets the doubtful card aside."),
        "vitrine" to Scene(2,
            "Les créateurs autorisent le moulin, mais gardent leurs brouillons privés. 1) Tout montrer  2) Exposer le moulin seul",
            "The creators allow the windmill but keep their drafts private. 1) Show everything  2) Display only the windmill",
            "Le moulin entre dans la vitrine. Les brouillons restent avec leurs auteurs.",
            "The windmill goes on display. The creators keep their drafts."),
        "etiquette" to Scene(1,
            "Quelle étiquette décrit le travail ? 1) Ailes de Lune, socle de Sol  2) Tout par Plume",
            "Which label describes the work? 1) Blades by Lune, base by Sol  2) Everything by Plume",
            "Chaque créateur retrouve sa contribution sur l’étiquette.",
            "Each creator can see their contribution on the label."),
        "pause" to Scene(2,
            "Sol demande une pause pendant la visite. 1) Continuer malgré tout  2) Fermer le rideau",
            "Sol asks for a break during the visit. 1) Carry on anyway  2) Close the curtain",
            "Le rideau se ferme. Lune et Sol pourront choisir ensemble de reprendre la visite.",
            "The curtain closes. Lune and Sol can decide together whether to resume the visit."),
        "hommage" to Scene(1,
            "La visite est finie. 1) Rendre le moulin et remercier Lune et Sol  2) Garder le moulin sans demander",
            "The visit is over. 1) Return the windmill and thank Lune and Sol  2) Keep it without asking",
            "Le moulin retrouve ses créateurs. Tu as reconnu leur travail et respecté leurs choix.",
            "The windmill is back with its creators. You gave them credit and respected their choices.")
    )
    private fun tr(fr: String, en: String) = if (Langue.courante=="fr") fr else en

    fun texte(cle: String): String? {
        if (cle=="hist.crypte.fin") return tr(
            "Le Sphinx s’incline. Tu as vérifié les indices, reconnu le travail de Lune et de Sol et respecté leur accord. Voici ton sceau miniature !",
            "The Sphinx bows. You checked the clues, gave Lune and Sol credit and respected their wishes. Here is your miniature seal!")
        val id = cle.substringBeforeLast('.').substringAfter("hist.").substringBefore('.')
        val mots = Commandes.accords[id] ?: return null
        if (cle=="hist.$id.titre") return when (id) {
            "cr4" -> tr("Le secret de Plume", "Plume’s secret")
            "cr5" -> tr("Le coffre de Lune", "Lune’s chest")
            "cr6" -> tr("Le dessin et l’accord", "Permission to share")
            "cr7" -> tr("Le sac du Port", "The Port bag")
            "cr8" -> tr("La promesse de demain", "Tomorrow’s promise")
            "cr9" -> tr("Le registre du Port", "The Port log")
            "cr10" -> tr("La rumeur de la Forge", "The Forge rumor")
            "cr11" -> tr("Les neuf copies", "The nine copies")
            "cr12" -> tr("Les traces du travail", "Clues to the work")
            "cr13" -> tr("Le carton des créateurs", "The creators’ card")
            "cr14" -> tr("La vitrine des inventions", "The invention showcase")
            else -> return null
        }
        val index = cle.substringAfter("hist.$id.").substringBefore('.').toIntOrNull() ?: return null
        val s = scenes.getValue(mots.getOrNull(index) ?: return null)
        return when (cle.substringAfterLast('.')) {
            "dit" -> tr(s.fr, s.en) + "\n" + tr("Remplace ? par 1 ou 2.", "Replace ? with 1 or 2.")
            "bravo" -> tr(s.raison, s.reason)
            "adulte" -> tr("Choisis un numéro. Ne donne aucune information personnelle.",
                "Choose a number. Never give personal information.")
            else -> null
        }
    }

    fun carnet(j: Jeu) = buildString {
        val acquis = j.extra.optJSONObject("accordSphinx") ?: return@buildString
        for (mot in scenes.keys) if (acquis.optBoolean(mot)) appendLine("[$mot] (ok)")
    }

    fun repondre(j: Jeu, id: String, ligne: String): Commandes.Reponse {
        fun retour(texte: String, pause: Boolean = true) =
            Commandes.Reponse("Simulation • Termina\n$texte", couleur=Commandes.BLEU, sansTour=pause)
        val mot = ligne.substringAfter(' ').substringBefore(' ')
        val i = Commandes.accords.getValue(id).indexOf(mot)
        if (i !in 0..j.etape) return retour(tr("Relis ta mission avec +.", "Review your task with +."))
        val scene = scenes.getValue(mot)
        val raison = tr(scene.raison, scene.reason)
        if (ligne != "crypte $mot ${scene.choix}") return retour(tr("Réessaie. ", "Try again. ")+raison)
        if (i < j.etape) return retour(raison)
        j.module("accordSphinx").put(mot, true)
        return retour(raison, false)
    }
}

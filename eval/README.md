# Évaluation de l'IA

Jedha demande au moins une métrique chiffrée sur la sortie de l'IA (« It looks good is not evaluation »).

## E1 : extraction des profils (nœud « 2a. IA : profil depuis le texte »)

**Ce qu'on mesure** : à partir du texte libre d'un joueur, l'IA remplit-elle les bons champs, sans rien deviner ?

- Jeu de test : les 66 textes libres des 15 scénarios de démo (`organizer/demo_scenarios.py`), dont 13 vides.
- Vérité terrain : `extraction/attendus.json`, un profil attendu par joueur, écrit à la main à partir du **texte seul** (le formulaire est fusionné ensuite par du code, il n'est pas évalué ici).
- Le script envoie à gpt-4o-mini exactement le prompt du nœud 2a, lu dans `n8n/workflow_game_night.json`. Si le prompt change dans n8n, réexporter le workflow suffit.

**Vérité terrain fusionnée le 14 déc.** Trois membres de l'équipe ont annoté les 66 textes (`extraction/annotations/`). `python eval/extraction/fusionner_annotations.py` les fusionne par vote majoritaire (2 sur 3, champ par champ et élément par élément), retire les valeurs absentes de la table vocabulary, réécrit `attendus.json` et produit `extraction/fusion_rapport.md` : accord entre annotateurs (le plafond réaliste pour l'IA), désaccords complets à trancher (`to_check` non null), valeurs hors vocabulaire.

**Convention relue le 11 déc.** Un jeu noté à la fois dans `cited_games_to_replay` et `cited_games_to_try` (ex. « Avalon ! Avalon ! Avalon ! ») veut dire « l'une ou l'autre liste » : le script compte juste si l'IA le met dans l'une des deux.

**Lancer** (depuis la racine du dépôt, environnement virtuel du site activé, avec `LITELLM_API_KEY` dans `.env`, voir `.env.example`) :

```bash
python eval/extraction/evaluer_extraction.py --self-test         # vérifie le calcul, sans appel IA
python eval/extraction/evaluer_extraction.py                     # réglages actuels du nœud 2a (température 0,2)
python eval/extraction/evaluer_extraction.py --temperature 0     # pour comparer
python eval/extraction/evaluer_extraction.py --schema            # Structured Outputs (json_schema strict)
python eval/extraction/evaluer_extraction.py --runs 3            # moyenne de 3 passages (stabilité)
```

**Température (mesure du 15 déc., vérité terrain fusionnée, `--runs 3`)** : aucune différence nette entre 0 et 0,2, donc 2a et 5a restent à 0,2.

| | t = 0 | t = 0,2 |
|---|---|---|
| Profils entièrement justes (moyenne) | 66,7 % | 67,2 % |
| Écart entre les 3 passages | 63,6 à 69,7 % | 66,7 à 68,2 % |
| Durée : valeurs devinées (moyenne) | 0,3 | 0,7 |
| Thèmes : F1 | 0,70 | 0,73 |
| Jeux cités : F1 | 0,83 | 0,82 |
| JSON invalides | 0 | 0 |

À 0, le modèle n'est pas plus stable (les 3 passages varient même davantage). Les erreurs restantes sont les mêmes aux deux températures (ex. « je ramène Coup et Skull » non compris comme possédés, « rapide » converti en 60 au lieu de 30) : elles viennent du prompt, pas du hasard. Fichiers (en local) : `extraction/resultats/2026-12-15_*`.

**Correction du prompt 2a (15 déc.)** : les erreurs des 6 passages du 15 déc. (t = 0 et 0,2) ont été classées par cause, et le prompt reçoit une règle générale par cause, sans reprendre les phrases des scénarios :

| Cause | Exemples d'erreurs E1 | Règle ajoutée |
|---|---|---|
| Possession non reconnue | jeux apportés ou « à la maison » rangés dans « à rejouer » | verbes de possession (avoir, apporter, ramener…) ; possédé = liste indépendante, jamais un souhait à lui seul |
| Envie de changer | jeu trop joué, jeu à usage unique déjà fini, rangés dans « à rejouer » | « à éviter » = ne pas y jouer ce soir, même si aimé avant ; Exit / Unlock finis |
| À rejouer / à essayer | jeu joué souvent mis dans « à essayer » | définition de chaque liste ; une hésitation garde l'envie |
| Noms inventés ou réécrits | description (« un jeu de … ») prise pour un titre, titre « corrigé » | un titre = nom propre ; recopier les mots du joueur, seul l'article de tête part |
| Durée | « rapide » converti en 60 ; heure de départ convertie en durée | table des durées vagues appliquée telle quelle ; une heure d'horloge n'est jamais une durée |
| Complexité | « rapide » ou « je débute » donnent « easy » ; « du lourd » oublié | complexité = poids des règles, ni la durée ni l'expérience |
| Mode | « en équipes » donne « cooperative » ; « se taper dessus » oublié | définition des 3 modes (équipes adverses / traître = mixed) |
| Thèmes | thème déduit d'un titre cité, d'un dessin ou d'une activité | thèmes seulement depuis les mots du joueur, jamais depuis un titre ; liste de mots par thème |
| Hasard | « des dés » oublié | dés ou hasard demandés = high, « un peu » = medium |

**Mesure de la version 1 (15 déc. 1 h, `--runs 3`)** : 65,2 % de profils justes (67,2 % avant). Durée 99,5 %, complexité 99 %, hasard 100 %, mode 95,5 %, jeux à éviter F1 0,94 : corrigés. Mais deux règles trop strictes ont fait reculer d'autres champs : « à rejouer » réservé aux jeux « déjà joués et aimés » (les jeux simplement proposés partaient dans « à essayer » : rappel 0,64) et thèmes limités au décor (peur, rire et gestion oubliés). Fichier (en local) : `extraction/resultats/2026-12-15_0105_t0.2.json`.
**Version 2** : « à rejouer » redevient la liste par défaut d'un jeu cité sans réserve (« à essayer » seulement si le jeu est nouveau pour le joueur) ; thèmes déduits aussi de ce que le joueur aime ressentir ou faire ; types seulement quand le joueur nomme un genre (une mécanique n'est pas un type) ; jouer en même temps n'est pas un mode ; possession notée même quand la phrase continue par « mais ». **Mesure de la version 2 (15 déc. 1 h 37, `--runs 3`), prompt actuel du nœud 2a** :

| | Avant correction | v1 | v2 (actuelle) | Annotateurs humains |
|---|---|---|---|---|
| Profils entièrement justes | 67,2 % | 65,2 % | **77,8 %** (77,3 à 78,8 %) | 89 % |
| Mode / complexité / hasard / durée (exactitude) | 92 / 92 / 98,5 / 96 % | 95,5 / 99 / 100 / 99,5 % | 95,5 / 99 / 99,5 / 100 % | |
| Thèmes : F1 | 0,73 | 0,74 | 0,75 | 0,92 |
| Types : F1 | 0,49 | 0,55 | 0,56 | 0,79 |
| Jeux cités : F1 | 0,82 | 0,79 | **0,92** | 0,99 |
| JSON invalides | 0 | 0 | 0 | |

Erreurs restantes (v2) : thèmes oubliés (peur, rire, gestion) ou ajoutés (fantasy), types (une mécanique prise pour un type), « le jeu du renard » pris pour un titre, possession seule rangée aussi dans une autre liste, et les annotations douteuses listées plus haut (Léa, Mehdi, Diego, Sacha).

Limite : le prompt est corrigé et mesuré sur les mêmes 66 textes ; le gain mesuré est donc un peu optimiste. Le prompt est plus long (environ 1 000 tokens de plus par joueur, en partie mis en cache par OpenAI) : vérifier le coût par soirée dans l'archive.

**Annotations à revoir en équipe** (l'IA ne peut pas les réussir avec des règles générales cohérentes) :
- famille / Léa « Je veux gagner ! » : `mixed` attendu, alors que la règle du mode donnerait `competitive` (ou null).
- bluff / Mehdi et marathon / Diego : mode déjà à trancher (voir `fusion_rapport.md`).
- « histoire » : adventure attendu pour Maëlys, rien pour Lou ni Régis (Régis : type thematic).
- « d'habitude X, mais ce soir … » : strategy gardé pour Marc, retiré pour Sacha.

Environ 1 à 2 minutes par passage (66 appels). Chaque passage écrit un fichier dans `extraction/resultats/` avec les métriques et le détail des profils faux. Ce dossier est ignoré par git (`.gitignore`) : les résultats restent sur le poste de chacun, et les chiffres utiles sont recopiés dans ce README.

**Page « Fiabilité » du site (réservée à l'équipe connectée, `/fiabilite/`)** : courbe des profils entièrement justes mesure après mesure, avec la référence humaine (89 %), et tableau par champ. Les fichiers de `extraction/resultats/` restant en local, on les charge dans la base du site :

```bash
python manage.py import_measurements                       # tout le dossier extraction/resultats/
python manage.py import_measurements eval/extraction/resultats/2026-12-15_0137_t0.2.json --label "v2" --note "prompt actuel"
```

Sans `--label`, une mesure reçoit un libellé provisoire (date, température), à changer en relançant avec `--label` ou dans l'admin Django. Réimporter un fichier garde son libellé. Une mesure d'avant le 14 déc. est marquée « ancienne vérité terrain » (point creux sur la courbe) ; `--ground-truth merged|old` force le choix. La référence humaine vient de `fusion_rapport.md` (`organizer/evaluation.py`, à mettre à jour si les annotations sont refusionnées).

**Métriques**

| Métrique | Champs | Sens |
|---|---|---|
| Exactitude (accuracy) | preferred_mode, complexity, luck, max_game_duration_min | part des joueurs où la valeur est exacte (un `null` attendu et renvoyé compte comme juste) |
| Devinés | mêmes champs | l'IA remplit un champ alors que le texte ne dit rien : la règle « ne jamais deviner » est violée |
| Oubliés | mêmes champs | le texte dit quelque chose, l'IA renvoie `null` |
| Précision, rappel, F1 | preferred_types, preferred_themes, jeux cités | précision = ce que l'IA renvoie est juste ; rappel = ce qui est attendu est trouvé |
| Profils entièrement justes | tous | part des joueurs sans aucune erreur |
| JSON invalides | - | réponses impossibles à lire |

Les noms de jeux sont comparés sans accents, majuscules ni ponctuation (« Télestrations » = « telestrations »), et un nom contenu dans l'autre compte comme juste (« Descent » ~ « Descent 2e édition »). `personal_note` et `wishes_en` (texte libre) ne sont pas notés ici.

**Pour la présentation** : une phrase du type « sur 66 textes, l'IA trouve la bonne durée dans X % des cas et ne devine aucune valeur ; en passant la température à 0, la part de profils entièrement justes passe de X à Y % ».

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

À 0, le modèle n'est pas plus stable (les 3 passages varient même davantage). Les erreurs restantes sont les mêmes aux deux températures (ex. « je ramène Coup et Skull » non compris comme possédés, « rapide » converti en 60 au lieu de 30) : elles viennent du prompt, pas du hasard. Fichiers : `extraction/resultats/2026-12-15_*`.

Environ 1 à 2 minutes par passage (66 appels). Chaque passage écrit un fichier dans `extraction/resultats/` avec les métriques et le détail des profils faux.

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

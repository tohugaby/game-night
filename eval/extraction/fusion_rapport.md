# Fusion des annotations E1 (extraction des profils)

Annotateurs : tom, luc, giao. 66 joueurs, 10 champs par joueur.
Généré par `fusionner_annotations.py` : ne pas modifier à la main, relancer le script.

## Accord entre annotateurs

- Champs où les 3 annotateurs sont d'accord : 95% (630/660)
- Profils identiques chez les 3 annotateurs : 71% (47/66)
- Profils identiques entre deux annotateurs : 80% en moyenne

Un annotateur noté comme s'il était l'IA, contre la vérité fusionnée (même calcul que `evaluer_extraction.py`), moyenne et écart des annotateurs (sans les nommer) :

| Métrique | Moyenne | Écart |
|---|---|---|
| Profils entièrement justes | 89% | 86% à 94% |
| Mode (exactitude) | 95% | 94% à 97% |
| Durée max (exactitude) | 100% | 100% à 100% |
| Types (F1) | 79% | 67% à 89% |
| Thèmes (F1) | 92% | 87% à 96% |
| Jeux cités (F1) | 99% | 97% à 100% |

Limite : les 3 annotateurs sont partis du même fichier pré-rempli, ce qui gonfle l'accord.

## Désaccords complets (à trancher en équipe)

- **bluff / Mehdi** « Moi je joue surtout à Magic, mais je veux bien tester un jeu de traître. » : `preferred_mode` : "mixed", null, "competitive". Valeur provisoire : "mixed".
- **marathon / Diego** « Spirit Island en coop, ça repose entre deux jeux compétitifs. » : `preferred_mode` : "mixed", null, "cooperative". Valeur provisoire : "mixed".

## Changements par rapport à l'annotation de tom

- famille / Léa : `preferred_mode` null -> "mixed"
- horreur / Chloé : `preferred_themes` ["horror"] -> ["horror", "fantasy"]
- enfants / Malo : `preferred_mode` "cooperative" -> null
- texte_seul / Sacha : `preferred_types` ["strategy"] -> []

## Valeurs hors vocabulaire retirées (besoins possibles)

Orthographes ramenées au vocabulaire avant le vote : economic -> economy, science fiction -> science_fiction, murder mystery -> mystery, ambiance -> party.

- experts / Nadia : `preferred_themes` = "card_game"
- enfants / Noé : `preferred_themes` = "city_building"
- enfants / Noé : `preferred_themes` = "wargame"
- enfants / Malo : `preferred_themes` = "animals"
- pause_dej / Fatou : `preferred_themes` = "card_game"

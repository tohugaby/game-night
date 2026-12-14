# Notes du workflow game-night (Sticky Notes)

Positions relatives au coin haut gauche de la note 0. Raccourci n8n : **Shift + S** ajoute une note. Le texte accepte le Markdown. Couleur : icône palette au survol.

## 0 · Vue d'ensemble
*Position (0, 0), taille 2420 × 200*

```
## 0 · Vue d'ensemble
Le site envoie les joueurs → l'IA comprend chaque joueur → la base de jeux (RAG) propose des candidats → Python note et planifie → l'IA rédige les présentations → réponse au site + enregistrement en base.
**Règle d'or : l'IA ne calcule rien et n'invente aucun jeu.**
```

## ① Réception : un élément par joueur
*Position (0, 240), taille 780 × 540*

```
## ① Réception : un élément par joueur
Le site Django envoie la soirée en JSON. On lit la liste des valeurs autorisées (table `vocabulary`), puis on crée **un élément par joueur** et on lui colle ce vocabulaire (Merge, nœud 1d).
```

## ② Profil de chaque joueur : IA + règles
*Position (820, 240), taille 540 × 540*

```
## ② Profil de chaque joueur : IA + règles
**IA** : lit le texte libre et en extrait des valeurs autorisées (thèmes, mode, durée…).
**Code** : fusionne avec le formulaire selon les règles d'équipe (le formulaire prime, la contrainte la plus stricte gagne).
```

## ③ Critères du groupe et recherche RAG
*Position (1400, 240), taille 1020 × 540*

```
## ③ Critères du groupe et recherche RAG
**Python** fixe les filtres du groupe (âge du plus jeune, durée max, complexité…). Le texte des envies devient un **vecteur** (embedding), puis `search_games` cherche les jeux les plus proches **parmi ceux qui passent les filtres SQL**.

**Aucun jeu trouvé ?** 3d aiguille vers 3e, qui répond tout de suite au site avec les filtres à assouplir.
```

## ④ Candidats : jeux trouvés + jeux cités
*Position (0, 820), taille 780 × 380*

```
## ④ Candidats : jeux trouvés + jeux cités
On réunit les jeux trouvés + les jeux **cités** par les joueurs (à rejouer, à essayer, possédés). SQL : catégories, mécaniques et raison d'un éventuel refus. JS : prépare un dossier compact pour l'IA.
```

## ⑤ Notes traduites en tags + anti-invention
*Position (820, 820), taille 540 × 380*

```
## ⑤ Notes traduites en tags + anti-invention
**IA** : traduit seulement les notes (organisateur, joueurs) en **tags BGG** pris dans une liste fermée.
**Contrôle** : jette tout tag ou pseudo inventé et le compte (anti-invention).
```

## ⑥ Scores et planning en Python
*Position (1400, 820), taille 1020 × 380*

```
## ⑥ Scores et planning en Python
Grille de score par joueur (base 5, bonus mode/thème/tags/jeux cités), moyenne du groupe, doublons d'édition retirés. Puis jusqu'à 3 propositions avec **horaires calculés** (règles, transitions, pause).
```

## ⑦ Descriptions des jeux retenus
*Position (0, 1240), taille 400 × 336*

```
## ⑦ Descriptions des jeux retenus
Lit dans la base la description des jeux retenus, en **un seul** élément (json_agg).
```

## ⑧ Textes IA, coût IA et réponse au site
*Position (440, 1240), taille 1260 × 336*

```
## ⑧ Textes IA, coût IA et réponse au site
**IA** : une phrase par jeu et par proposition, **uniquement** à partir des descriptions. **JS** : garde seulement les textes des jeux connus, ajoute profils et compteurs. **Coût** : JS relève les tokens de chaque appel IA, Python applique la grille de prix (`metrics.ai_cost`). Réponse renvoyée au site.
```

## ⑨ Enregistrement en base
*Position (1740, 1240), taille 680 × 336*

```
## ⑨ Enregistrement en base
Insère la soirée dans `game_nights` (demande, profils, réponse, compteurs dont le coût IA). Placé **après** la réponse et en *Continue* : une panne de base ne bloque pas le site.
```

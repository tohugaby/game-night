# Notes du workflow game-night (Sticky Notes)

Raccourci n8n : **Shift + S** ajoute une note. Le texte accepte le Markdown. Couleur : icône palette au survol.

## 0 · Vue d'ensemble
*Position ≈ (600, -1120), taille 1840 × 200*

```
## 0 · Vue d'ensemble
Le site envoie les joueurs → l'IA comprend chaque joueur → la base de jeux (RAG) propose des candidats → Python note et planifie → l'IA rédige les présentations → réponse au site + enregistrement en base.
**Règle d'or : l'IA ne calcule rien et n'invente aucun jeu.**
```

## ① Réception et découpage
*Position ≈ (600, -880), taille 780 × 475*

```
## ① Réception et découpage
Le site Django envoie la soirée en JSON. On lit la liste des valeurs autorisées (table `vocabulary`), puis on crée **un élément par joueur** et on lui colle ce vocabulaire (Merge).
```

## ② Profil de chaque joueur
*Position ≈ (1400, -880), taille 500 × 475*

```
## ② Profil de chaque joueur
**IA** : lit le texte libre et en extrait des valeurs autorisées (thèmes, mode, durée…).
**Code** : fusionne avec le formulaire selon les règles d'équipe (le formulaire prime, la contrainte la plus stricte gagne).
```

## ③ Recherche des jeux (RAG)
*Position ≈ (1920, -880), taille 720 × 475*

```
## ③ Recherche des jeux (RAG)
**Python** fixe les filtres du groupe (âge du plus jeune, durée max, complexité…). Le texte des envies devient un **vecteur** (embedding), puis `search_games` cherche les jeux les plus proches **parmi ceux qui passent les filtres SQL**.

**Aucun jeu trouvé ?** 6b-2 aiguille vers 6b-3, qui répond tout de suite au site avec les filtres à assouplir.
```

## ④ Candidats et dossier
*Position ≈ (600, -355), taille 780 × 320*

```
## ④ Candidats et dossier
On réunit les jeux trouvés + les jeux **cités** par les joueurs (à rejouer, à essayer, possédés). SQL : catégories, mécaniques et raison d'un éventuel refus. JS : prépare un dossier compact pour l'IA.
```

## ⑤ IA encadrée + contrôle
*Position ≈ (1400, -355), taille 500 × 320*

```
## ⑤ IA encadrée + contrôle
**IA** : traduit seulement les notes (organisateur, joueurs) en **tags BGG** pris dans une liste fermée.
**Contrôle** : jette tout tag ou pseudo inventé et le compte (anti-invention).
```

## ⑥ Notes et planning en Python
*Position ≈ (1920, -355), taille 370 × 320*

```
## ⑥ Notes et planning en Python
Grille de score par joueur (base 5, bonus mode/thème/tags/jeux cités), moyenne du groupe, doublons d'édition retirés. Puis jusqu'à 3 propositions avec **horaires calculés** (règles, transitions, pause).
```

## ⑦ Descriptions
*Position ≈ (600, 0), taille 260 × 300*

```
## ⑦ Descriptions
Lit dans la base la description des jeux retenus, en **un seul** élément (json_agg).
```

## ⑧ Rédaction et réponse
*Position ≈ (880, 0), taille 640 × 300*

```
## ⑧ Rédaction et réponse
**IA** : une phrase par jeu et par proposition, **uniquement** à partir des descriptions. **JS** : garde seulement les textes des jeux connus, ajoute profils et compteurs. Réponse renvoyée au site.
```

## ⑨ Enregistrement
*Position ≈ (1540, 0), taille 360 × 300*

```
## ⑨ Enregistrement
Insère la soirée dans `game_nights` (demande, profils, réponse, compteurs). Placé **après** la réponse et en *Continue* : une panne de base ne bloque pas le site.
```

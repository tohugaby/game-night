# Dés 3D (animation d'attente)

Six dés (d4, d6, d8, d10, d12, d20) lancés au hasard sur un tapis pendant que la soirée se prépare,
et un petit d20 dans la pastille d'en-tête. Three.js pour l'image, cannon-es pour la physique.

- `dice.js` : le code source (commenté). Le site sert la version compilée `../static/organizer/dice.bundle.js`.
- Reconstruire après une modification (Node 18+) :
  ```bash
  cd organizer/dice_src
  npm install
  npm run build
  ```
- Branchement : `pending.js` charge le fichier au premier lancement (`SoireePending.dice(élément, "tray" | "mini")`) ;
  `app.js` crée le plateau `.dice-tray` dans la zone résultat. L'animation s'arrête d'elle-même quand l'élément
  quitte la page (résultat arrivé).
- Sans WebGL ou si le fichier ne charge pas : le plateau est retiré, l'attente s'affiche comme avant.
- « Réduire les animations » (réglage système) : dés posés, image fixe.
- Couleurs selon le thème (`PALETTES` dans `dice.js`) ; tapis et cadre en CSS (`style.css`, `theme-jdr.css`).

# Dés 3D (animation d'attente)

Six dés (d4, d6, d8, d10, d12, d20) lancés au hasard sur un plateau pendant que la soirée se prépare,
et un petit d20 dans la pastille d'en-tête. Three.js pour l'image, cannon-es pour la physique.

- `dice.js` : dés, physique et plateau (code commenté). `scenery.js` : décor heroic fantasy du thème jdr
  (sol de donjon dallé, cercle de runes, figurines chevalier, mage et dragon, obstacles pour les dés ;
  château, montagnes et arbres au fond). Mode sombre du système (`prefers-color-scheme: dark`) : version
  dark fantasy (chevalier noir, nécromancien, dragon d'ébène, château maudit, volcans).
- Logo : le dé à côté du titre passe en 3D (mode `logo`), monté par `pending.js` une fois la page chargée.
  Tout est dessiné par le code, sans image ni modèle externe.
- Le site sert la version compilée `../static/organizer/dice.bundle.js`.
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
- Couleurs selon le thème (`PALETTES` dans `dice.js`). Thème jdr : décor `scenery.js`, cadre en bois en CSS ;
  thème ludique : tapis mauve en CSS.

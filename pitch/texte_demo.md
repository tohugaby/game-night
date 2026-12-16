# Démo : texte à lire par Tom (moins de 3 minutes)

Mis à jour le 15 déc. 2026. À mettre à jour à chaque changement du site ou du workflow qui touche ce texte.
Entre crochets : ce qu'on fait à l'écran. Le reste se lit tel quel.

Avant la démo : lancer une soirée une fois sur le navigateur de la démo et cliquer « Autoriser » pour les notifications
(sinon le navigateur pose la question en pleine démo). La notification « Votre soirée est prête » s'affichera alors
pendant la partie 2, sur l'onglet n8n : c'est le signal pour passer à la partie 3.
Être connecté (compte de l'équipe) et avoir chargé les mesures : `python manage.py import_measurements`, puis un `--label` par fichier
(« Prompt d'origine », « v1 », « v2 »…), pour que la page Fiabilité montre la courbe.

Déroulé : on lance la soirée sur le site, on présente le workflow n8n pendant la préparation,
puis on revient au site pour le résultat. Si le résultat arrive avant la fin du workflow, finir
la phrase en cours et passer directement à la partie 3 : chaque phrase de la partie 2 tient seule.

## 1. Lancer la soirée (environ 35 s)

**[Page d'accueil]**
Voici Game Night. L'organisateur crée la soirée : la date, l'heure de début et de fin.

**[Bouton « Scénario de démo » → « Notre soirée : l'équipe Game Night »]**
Ce bouton remplit le formulaire avec notre soirée, à nous quatre.

**[Onglet de Luc]**
Un onglet par joueur : un pseudo, un âge, et des envies écrites comme on parle. Le reste est facultatif.

**[Clic sur « Préparer la soirée »]**
On lance. Les dés roulent, et le site nous préviendra quand c'est prêt, même depuis un autre onglet. En attendant, regardons ce qui se passe.

## 2. Pendant la préparation : le workflow n8n (environ 1 min 10)

**[Onglet n8n, exécution en cours]**
Derrière, un seul workflow n8n, en neuf blocs.

**[① Réception]** Le site envoie la soirée, et le workflow crée un élément par joueur.

**[② Profil de chaque joueur]** Pour trouver des jeux, l'IA range le texte de chaque joueur dans nos catégories, puis le code le fusionne avec le formulaire.

**[③ Critères du groupe et recherche RAG]** Python fixe les critères du groupe, et la base cherche les jeux proches de nos envies, parmi ceux qui passent les filtres.

**[④ Candidats]** Les jeux cités par les joueurs sont ajoutés, avec la raison d'un éventuel refus.

**[⑤ Tags et anti-invention]** Pour noter les jeux trouvés, l'IA traduit les nuances de nos remarques en étiquettes, et tout ce qu'elle invente est jeté.

**[⑥ Scores et planning]** Python note chaque jeu pour chaque joueur et calcule les horaires.

**[⑦ Descriptions]** La base fournit la description des jeux retenus.

**[⑧ Textes, coût et réponse]** L'IA écrit une phrase par jeu, à partir de ces descriptions seulement, puis le coût est calculé et la réponse part au site.

**[⑨ Enregistrement]** La soirée est enregistrée en base, sans jamais bloquer le site.

**[Sortie d'erreur]** Si une étape importante échoue, le site affiche l'erreur tout de suite.

## 3. Le résultat sur le site (environ 1 min 15)

**[Retour au site, page du résultat]**
Voilà notre soirée : jusqu'à trois propositions, avec le planning. Sur chaque jeu, une phrase de présentation et la note sur 10 de chaque joueur, en couleur pour ceux qu'il va contenter.

**[Bloc « Demandes écartées »]**
Quand un jeu demandé est refusé, on dit pourquoi : trop complexe pour le groupe, trop long, ou pas adapté à l'âge.

**[Déplier « Ce que l'IA a compris »]**
Pour chaque joueur, son texte, et ce que l'IA en a tiré. Tout est vérifiable.

**[Face au public]**
Deux garde-fous : l'IA ne choisit que dans une liste fermée de valeurs, et tout ce qu'elle écrit sur un jeu inconnu est jeté.

**[Archive → détail de la soirée, pointer « Relancer cette demande »]**
Pour l'équipe, chaque soirée est archivée, avec son coût IA : environ deux millièmes de dollar pour quatre joueurs. Et on peut la relancer à l'identique.

**[Menu « Fiabilité »]**
Et on mesure l'IA au lieu de la croire : sur 66 textes annotés à la main, les profils compris sans erreur sont passés de 58 à 78 %. La ligne pointillée, c'est nous, les humains : 89 %.

**[Face au public]**
Chaque modification est vérifiée par des tests automatiques. En résumé : l'IA comprend, le code décide.

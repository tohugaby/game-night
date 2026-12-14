# Démo : texte à lire par Tom (moins de 3 minutes)

Mis à jour le 14 déc. 2026. À mettre à jour à chaque changement du site ou du workflow qui touche ce texte.
Entre crochets : ce qu'on fait à l'écran. Le reste se lit tel quel.

## Le site (environ 1 min 40)

**[Page d'accueil]**
Voici Game Night. L'organisateur crée la soirée : la date, l'heure de début et de fin.

**[Bouton « Scénario de démo » → « Notre soirée : l'équipe Game Night »]**
Ce bouton remplit le formulaire avec notre soirée, à nous quatre.

**[Onglet de Luc]**
Un onglet par joueur : un pseudo, un âge, et des envies écrites comme on parle. Le reste est facultatif.

**[Clic sur « Préparer la soirée »]**
On lance. Les dés roulent, et une pastille nous prévient quand c'est prêt.

**[Résultat]**
Jusqu'à trois propositions, avec le planning. Sur chaque jeu, une phrase de présentation et les joueurs qu'il va contenter.

**[Bloc « Demandes écartées »]**
Quand un jeu demandé est refusé, on dit pourquoi : trop complexe pour le groupe, trop long, ou pas adapté à l'âge.

**[Déplier « Ce que l'IA a compris »]**
Pour chaque joueur, son texte, et ce que l'IA en a tiré. Tout est vérifiable.

**[Face au public]**
Deux garde-fous : l'IA ne choisit que dans une liste fermée de valeurs, et tout ce qu'elle écrit sur un jeu inconnu est jeté.

**[Archive → détail de la soirée]**
Pour l'équipe, chaque soirée est archivée, avec son coût IA étape par étape : environ deux millièmes de dollar pour quatre joueurs.

**[Bouton « Relancer cette demande »]**
Et on peut relancer une soirée : le formulaire se remplit à l'identique.

## Le workflow n8n (environ 1 min 15)

**[Onglet n8n, exécution de la soirée]**
Derrière, un seul workflow n8n, en neuf blocs.

**[① Réception]** Le site envoie la soirée, et on crée un élément par joueur.

**[② Profil de chaque joueur]** L'IA range chaque texte dans des catégories, puis le code le fusionne avec le formulaire.

**[③ Critères du groupe et recherche RAG]** Python fixe les critères du groupe, et la base cherche les jeux proches de nos envies, parmi ceux qui passent les filtres.

**[④ Candidats]** On ajoute les jeux cités, avec la raison d'un éventuel refus.

**[⑤ Tags et anti-invention]** L'IA traduit nos remarques en étiquettes, et ce qu'elle invente est jeté.

**[⑥ Scores et planning]** Python note chaque jeu pour chaque joueur et calcule les horaires.

**[⑦ Descriptions]** On lit la description des jeux retenus.

**[⑧ Textes, coût et réponse]** L'IA écrit une phrase par jeu, à partir de ces descriptions seulement. On calcule le coût et on répond au site.

**[⑨ Enregistrement]** La soirée est enregistrée en base, sans jamais bloquer le site.

**[Sortie d'erreur]** Si une étape importante échoue, le site affiche l'erreur tout de suite.

**[Face au public]**
Chaque modification est vérifiée par des tests automatiques. En résumé : l'IA comprend, le code décide.

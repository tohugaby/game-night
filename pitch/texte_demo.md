# Démo : texte à lire par Tom (moins de 3 minutes)

Mis à jour le 14 déc. 2026. À mettre à jour à chaque changement du site ou du workflow qui touche ce texte.
Entre crochets : ce qu'on fait à l'écran. Le reste se lit tel quel.

## Le site (environ 1 min 15)

**[Page d'accueil]**
Voici Game Night. L'organisateur indique la date, l'heure de début et l'heure de fin.

**[Bouton « Scénario de démo » → « Notre soirée : l'équipe Game Night »]**
Ce bouton remplit le formulaire. Voici notre soirée, à nous quatre.

**[Onglet de Luc]**
Un onglet par joueur. Il suffit d'un pseudo, d'un âge et d'envies écrites comme on parle. Le reste est facultatif, et les jeux se choisissent dans notre base, par autocomplétion.

**[Clic sur « Préparer la soirée »]**
On lance. Les dés roulent, et on peut même changer de page : une pastille nous prévient quand c'est prêt.

**[Résultat]**
Voilà : jusqu'à trois propositions, avec les horaires, et pour chaque jeu une phrase qui dit pourquoi il nous plaira.

**[Déplier le profil d'un joueur]**
Ici, ce que l'IA a compris de chacun. On peut vérifier.

**[Archive → détail de la soirée]**
Chaque soirée est archivée, avec son coût IA : environ deux millièmes de dollar pour quatre joueurs.

## Le workflow n8n (environ 1 min 30)

**[Onglet n8n, exécution de la soirée]**
Derrière, un seul workflow n8n, en neuf blocs.

**[① Réception]** Le site envoie la soirée, et on crée un élément par joueur.

**[② Profil de chaque joueur]** L'IA range chaque texte dans des catégories, puis le code le fusionne avec le formulaire.

**[③ Critères du groupe et recherche RAG]** Python fixe les critères du groupe, et la base cherche les jeux proches de nos envies, parmi ceux qui passent les filtres.

**[④ Candidats]** On y ajoute les jeux cités par les joueurs.

**[⑤ Tags et anti-invention]** L'IA traduit nos remarques en étiquettes, et tout ce qu'elle invente est jeté.

**[⑥ Scores et planning]** Python note chaque jeu pour chaque joueur et calcule les horaires.

**[⑦ Descriptions]** On lit la description des jeux retenus.

**[⑧ Textes, coût et réponse]** L'IA écrit une phrase par jeu, uniquement à partir de ces descriptions, puis on calcule le coût et on répond au site.

**[⑨ Enregistrement]** La soirée est enregistrée en base, sans jamais bloquer le site.

**[Sortie d'erreur]** Si une étape importante échoue, le site affiche l'erreur tout de suite.

**[Retour face au public]**
Et à chaque modification, des tests automatiques vérifient le site et les calculs. En résumé : l'IA comprend, le code décide.

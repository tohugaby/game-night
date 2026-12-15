// Nœud « 5b. Contrôle anti-invention » (Code, JavaScript, Run Once for All Items)
// But : lire la réponse de l'IA (5a) et ne garder que des tags qui existent vraiment chez les candidats,
//       et des pseudos qui existent vraiment. L'IA ne peut donc rien ajouter : ni jeu, ni tag, ni joueur.
//       Deux entrées possibles : la réponse de 5a, ou directement le dossier 4c quand l'aiguillage 4d a sauté l'IA (aucune note).

// 1. Lire le dossier (plomberie n8n) et la réponse de l'IA
const dossier = $('4c. Préparation du dossier IA').first().json;
const aiSkipped = dossier.has_notes === false;                              // aucune note : 5a n'a pas tourné, rien à traduire
let answer = aiSkipped
  ? { organizer_note_tags: [], personal_note_tags: {} }                     // réponse vide, sans appel IA
  : $input.first().json.output?.[0]?.content?.[0]?.text;                     // objet si « JSON Object » est activé
if (typeof answer === 'string') {                                           // sécurité : texte, avec ou sans balises ```json
  try { answer = JSON.parse(answer.replace(/```(json)?/g, '').trim()); } catch (error) { answer = null; }
}

// 2. Filtrer les tags : seulement ceux de la liste envoyée à l'IA
const allowedTags = new Set(dossier.bgg_tags);
const inventedTags = new Set();                                             // tags inventés par l'IA, jetés
const keepAllowed = (tags) => (Array.isArray(tags) ? tags : [])
  .filter(tag => { if (allowedTags.has(tag)) return true; inventedTags.add(tag); return false; });

// 3. Filtrer les joueurs : seulement ceux qui ont vraiment une note perso
const withNote = new Set(dossier.players.filter(player => player.personal_note).map(player => player.nickname));
const personalTags = {};
for (const [nickname, tags] of Object.entries(answer?.personal_note_tags || {})) {
  if (withNote.has(nickname)) personalTags[nickname] = keepAllowed(tags);   // pseudo inventé ou sans note : ignoré
}

// 4. Sortie : le dossier complet + les tags validés + un rapport de contrôle
return [{ json: {
  ...dossier,
  organizer_note_tags: keepAllowed(answer?.organizer_note_tags),
  personal_note_tags: personalTags,
  ai_check: {
    ai_skipped: aiSkipped,                                                  // vrai : aucune note, l'appel IA 5a a été sauté
    ai_parse_ok: answer != null,                                            // != (et pas !==) : faux pour null ET pour undefined (IA en erreur)
    invented_tags: [...inventedTags],
    invented_tags_count: inventedTags.size,                                 // métrique d'évaluation : nombre d'inventions jetées
    players_without_answer: [...withNote].filter(nickname => !(nickname in personalTags)),
  },
} }];

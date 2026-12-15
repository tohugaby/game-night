// Nœud « 4c. Préparation du dossier IA » (Code, JavaScript, Run Once for All Items)
// But : réunir en UN seul élément tout ce que l'IA doit lire pour noter les jeux :
//       les candidats (recherche 3c + jeux cités jouables) avec leurs catégories et mécaniques BGG, les profils des joueurs,
//       les préférences du groupe, la note de l'organisateur, et les jeux cités refusés (avec la raison).

// 1. Lire les nœuds précédents (plomberie n8n = JavaScript)
const synthese = $('3a. Synthèse des critères').first().json;              // sortie du nœud 3a
const searchCandidates = $('4a. Regroupement des candidats').first().json.candidates || []; // jeux trouvés par 3c
const detailRows = $input.all()                                              // lignes du nœud 4b (fiches des candidats et des jeux cités)
  .map(item => item.json)
  .filter(game => game.bgg_id);                                              // « Always Output Data » peut envoyer un élément vide : on l'ignore
const detailsById = {};                                                      // bgg_id -> fiche (avec categories, mechanics, blocked_by)
for (const game of detailRows) detailsById[game.bgg_id] = game;

// 2. Qui a cité quel jeu, et dans quelle liste ? (bgg_id -> [{player, list}])
const citedLists = ['owned_games', 'games_to_replay', 'games_to_try'];
const idByName = {};                                                         // nom en minuscules -> bgg_id, pour les jeux reconnus
for (const game of [...searchCandidates, ...detailRows]) idByName[game.name.toLowerCase()] = game.bgg_id;
for (const game of detailRows) {                                             // noms écrits par les joueurs et retrouvés par ressemblance en 4b
  for (const citedName of game.cited_names || []) idByName[citedName.toLowerCase()] = game.bgg_id;  // ex. « dune imperium » -> 316554
}
for (const list of citedLists) {
  for (const game of synthese[list] || []) if (game.bgg_id) idByName[game.name.toLowerCase()] = game.bgg_id;
}
const citedBy = {};
const unknownCited = [];                                                     // jeux cités introuvables dans la base : jamais proposés
for (const list of citedLists) {
  for (const game of synthese[list] || []) {
    const id = game.bgg_id || idByName[game.name.toLowerCase()];             // sans bgg_id (cité dans le texte) : on cherche le même nom déjà reconnu
    if (!id) { unknownCited.push({ name: game.name, list, players: game.players }); continue; }
    citedBy[id] = citedBy[id] || [];
    for (const player of game.players) citedBy[id].push({ player, list });
  }
}

// 3. Fusionner les candidats, sans doublon (clé = bgg_id)
const byId = {};
for (const game of searchCandidates) {                                       // jeux trouvés par la recherche 3c
  const details = detailsById[game.bgg_id] || {};
  byId[game.bgg_id] = {
    ...game,
    categories: details.categories || [],
    mechanics: details.mechanics || [],
    source: citedBy[game.bgg_id] ? 'search+cited' : 'search',
    cited_by: citedBy[game.bgg_id] || [],
  };
}
const rejectedCited = [];                                                    // jeux cités mais bloqués par un filtre strict
for (const id of Object.keys(citedBy).map(Number)) {                         // jeux cités pas encore dans la liste
  const details = detailsById[id];
  if (byId[id] || !details) continue;
  if (details.blocked_by.length > 0) {                                       // au moins un filtre violé : pas jouable ce soir
    rejectedCited.push({ bgg_id: id, name: details.name, blocked_by: details.blocked_by, cited_by: citedBy[id] });
    continue;
  }
  const { blocked_by, ...game } = details;                                   // blocked_by vide : inutile pour la suite
  byId[id] = { ...game, source: 'cited', cited_by: citedBy[id] };
}

// 4. Profils allégés : seulement ce qui aide l'IA à noter
const players = synthese.players.map(player => ({
  nickname: player.nickname,
  age: player.age,
  experience: player.experience,
  preferred_mode: player.preferred_mode,
  preferred_types: player.preferred_types,
  preferred_themes: player.preferred_themes,
  complexity: player.complexity,
  luck: player.luck,
  personal_note: player.personal_note,
  games_to_avoid: (player.games_to_avoid || []).map(game => game.name),
}));

// 5. Y a-t-il au moins une note à traduire en tags ? Sinon, l'aiguillage 4d saute l'appel IA 5a (temps et coût en moins)
const hasText = (text) => typeof text === 'string' && text.trim() !== '';
const hasNotes = hasText(synthese.party.organizer_note) || players.some(player => hasText(player.personal_note));

// 6. Un seul élément en sortie = le dossier de l'IA
return [{ json: {
  party_id: synthese.party.party_id,
  organizer_note: synthese.party.organizer_note || null,
  has_notes: hasNotes,                                                       // lu par l'aiguillage 4d : faux = aucune note, 5a est sauté
  start_time: synthese.party.start_time,                                     // heure de début (« 21:00 »), pour le planning 6b
  end_time: synthese.party.end_time,                                         // heure de fin (peut être après minuit)
  total_duration_min: synthese.total_duration_min,
  group_preferences: synthese.group_preferences,
  players,
  candidates: Object.values(byId),
  candidate_ids: Object.keys(byId).map(Number),                              // servira au contrôle anti-invention (5b)
  bgg_tags: [...new Set(Object.values(byId)                                  // toutes les catégories et mécaniques des candidats, sans doublon :
    .flatMap(game => [...(game.categories || []), ...(game.mechanics || [])]))].sort(),  // la seule liste de mots que l'IA aura le droit d'utiliser
  rejected_cited: rejectedCited,
  unknown_cited: unknownCited,
} }];

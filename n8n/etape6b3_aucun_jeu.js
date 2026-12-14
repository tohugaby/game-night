// Nœud « 6b-3. Réponse aucun jeu » (Code, JavaScript, Run Once for All Items)
// But : quand 6b ne trouve aucun jeu, répondre tout de suite au site avec un message clair.
//       Sans cela, le workflow s'arrête sans répondre et le site attend le délai maximum.
//       Le message rappelle les filtres stricts du groupe, pour savoir lequel assouplir.
// Suite : 6e-4 renvoie cette réponse au site, puis 6f enregistre la soirée (sans jeu proposé).

// 1. Lire les filtres stricts calculés en Python (nœud 5)
const synthese = $('5. Synthèse Critères Soirée').first().json;
const filters = synthese.hard_filters;
const COMPLEXITY_FR = { easy: 'facile', medium: 'moyenne', hard: 'difficile' };
const LUCK_FR = { low: 'faible', medium: 'moyen', high: 'fort' };

// 2. Décrire chaque filtre en français (seulement ceux qui sont actifs)
const criteria = [`${filters.p_players} joueurs`, `à partir de ${filters.p_min_age} ans`];
if (filters.p_max_duration) criteria.push(`${filters.p_max_duration} min maximum par partie`);
if (filters.p_complexities?.length) {
  criteria.push('complexité ' + filters.p_complexities.map(value => COMPLEXITY_FR[value] || value).join(' ou '));
}
if (filters.p_max_luck) criteria.push(`hasard ${LUCK_FR[filters.p_max_luck] || filters.p_max_luck} au plus`);
if (filters.p_exclude_ids?.length) criteria.push(`${filters.p_exclude_ids.length} jeu(x) à éviter exclu(s)`);

// 3. Même format que 6e-3, avec zéro proposition et un message lu par le site
return [{ json: {
  party_id: synthese.party.party_id,
  status: 'no_result',
  message: 'Aucun jeu de la base ne respecte tous les critères du groupe (' + criteria.join(', ')
    + '). Assouplissez un critère, par exemple la durée ou la complexité, puis relancez.',
  proposals: [],
  rejected_requests: [],
  player_profiles: synthese.players,                 // profils compris par l'IA, toujours affichés sur le site
  metrics: {                                         // mêmes clés que 6e-3, pour l'enregistrement en base (6f)
    invented_tags_count: 0,
    invented_texts_count: 0,
    ai_parse_ok: null,
    duplicates_removed_count: 0,
    games_without_pitch: [],
  },
} }];

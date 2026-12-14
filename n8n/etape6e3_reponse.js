// Nœud « 6e-3. Assembler la réponse » (Code, JavaScript, Run Once for All Items)
// But : fabriquer la réponse finale pour le site, au format du README :
//       {party_id, status, proposals, rejected_requests, player_profiles} + metrics (pour l'évaluation).
//       Les textes de l'IA (6e-2) sont recopiés SEULEMENT pour des jeux et propositions qui existent :
//       l'IA ne peut ni ajouter ni retirer un jeu.

// 1. Lire les nœuds précédents
const planning = $('6d. Planning soirée').first().json;                     // propositions calculées en Python
const synthese = $('5. Synthèse Critères Soirée').first().json;             // profils des joueurs
const descriptions = $('6e-1. Descriptions des jeux retenus').first().json.games || []; // fiches lues en base (mode, types, themes, thumbnail)
const traitsById = {};                                                      // bgg_id -> {mode, types, themes, thumbnail}
for (const row of descriptions) traitsById[row.bgg_id] = { mode: row.mode ?? null, types: row.types || [], themes: row.themes || [], thumbnail: row.thumbnail ?? null };
let answer = $('6e-2. IA explications').first().json.output?.[0]?.content?.[0]?.text; // réponse de l'IA, lue par son nom (6e-2a et 6e-2b sont intercalés)
const aiCost = $input.first().json.ai_cost ?? null;                        // coût IA calculé en Python par 6e-2b
if (typeof answer === 'string') {
  try { answer = JSON.parse(answer.replace(/```(json)?/g, '').trim()); } catch (error) { answer = null; }
}

// 2. Ranger les textes de l'IA en ne gardant que les bgg_id et rangs connus
const knownIds = new Set(planning.proposals.flatMap(proposal => proposal.games.map(game => game.bgg_id)));
const knownRanks = new Set(planning.proposals.map(proposal => proposal.rank));
let inventedCount = 0;                                                      // métrique : réponses de l'IA jetées
const pitches = {};
for (const entry of answer?.game_pitches || []) {
  const id = Number(entry.bgg_id);
  if (knownIds.has(id)) pitches[id] = entry.pitch_fr; else inventedCount += 1;
}
const reasons = {};
for (const entry of answer?.proposal_reasons || []) {
  const rank = Number(entry.rank);
  if (knownRanks.has(rank)) reasons[rank] = entry.reason_fr; else inventedCount += 1;
}

// 3. Recopier les textes dans les propositions (texte de secours si l'IA n'a rien écrit)
const proposals = planning.proposals.map(proposal => ({
  ...proposal,
  reason: reasons[proposal.rank] || proposal.title + '.',
  games: proposal.games.map(game => ({
    ...game,
    ...(traitsById[game.bgg_id] || { mode: null, types: [], themes: [], thumbnail: null }),  // caractéristiques + vignette BGG
    pitch: pitches[game.bgg_id] || null,
  })),
}));

// 4. La réponse complète
return [{ json: {
  party_id: planning.party_id,
  status: 'ok',
  proposals,
  rejected_requests: planning.rejected_requests,
  player_profiles: synthese.players,                                        // profils compris par l'IA, affichés repliés sur le site
  metrics: {                                                                // compteurs pour l'évaluation (enregistrés en base ensuite)
    invented_tags_count: planning.ai_check?.invented_tags_count ?? null,
    invented_texts_count: inventedCount,
    ai_parse_ok: Boolean(planning.ai_check?.ai_parse_ok) && answer != null,   // != : faux pour null ET pour undefined (IA en erreur)
    duplicates_removed_count: planning.duplicates_removed.length,
    games_without_pitch: [...knownIds].filter(id => !pitches[id]),
    ai_cost: aiCost,                                                        // coût IA de la préparation (tokens + dollars), affiché dans l'archive du site
  },
} }];

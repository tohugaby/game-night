// Mode : Run Once for Each Item. Entrée : la réponse de l'IA pour UN joueur.
// Le joueur d'origine (formulaire + vocab) est retrouvé par appariement avec le nœud 1d.
const player = $('1d. Ajout du vocabulaire').item.json;
const form = player.player_info || {};
const vocab = player.vocab || {};

// 1. Lire la réponse de l'IA : objet, ou texte JSON selon les réglages du nœud
let ai = $json.output?.[0]?.content?.[0]?.text ?? {};
let aiOk = true;
if (typeof ai === 'string') {
  try { ai = JSON.parse(ai); } catch (e) { ai = {}; aiOk = false; }  // JSON invalide : formulaire seul
}

// 2. Petits outils
const isSet = v => v !== null && v !== undefined;
const allowed = (field, v) => (vocab[field] || []).includes(v) ? v : null;            // valeur hors liste -> null
const allowedList = (field, list) => (list || []).filter(v => (vocab[field] || []).includes(v));
const union = (a, b) => [...new Set([...(a || []), ...(b || [])])];
const positiveInt = v => (Number.isInteger(v) && v > 0) ? v : null;
const source = (fromForm, fromText) =>
  isSet(fromForm) && isSet(fromText) ? 'both' : isSet(fromForm) ? 'player_info' : isSet(fromText) ? 'text' : null;

// Jeux : le formulaire donne {bgg_id, name}, le texte des noms seuls (bgg_id inconnu pour l'instant)
const unionGames = (formGames, citedNames) => {
  const games = [...(formGames || [])];
  for (const name of citedNames || []) {
    if (!games.some(g => (g.name || '').toLowerCase() === name.toLowerCase())) {
      games.push({ bgg_id: null, name });
    }
  }
  return games;
};

// 3. Règles de fusion validées sur Discord (8 déc.)
// complexity, luck, mode : le formulaire prime, sinon le texte, sinon null
const pick = (field, formValue, textValue) => {
  const f = allowed(field, formValue), t = allowed(field, textValue);
  return { value: isSet(f) ? f : t, source: source(f, t) };
};
const mode = pick('mode', form.preferred_mode, ai.preferred_mode);
const complexity = pick('complexity', form.complexity, ai.complexity);
const luck = pick('luck', form.luck, ai.luck);

// Durée max : la plus restrictive gagne (on ignore les null)
const formDuration = positiveInt(form.max_game_duration_min);
const textDuration = positiveInt(ai.max_game_duration_min);
const durations = [formDuration, textDuration].filter(isSet);

return {
  json: {
    nickname: player.nickname,                                // formulaire seul
    age: form.age,                                            // formulaire seul
    experience: allowed('experience', form.experience),       // formulaire seul
    preferred_mode: mode.value,
    complexity: complexity.value,
    luck: luck.value,
    max_game_duration_min: durations.length ? Math.min(...durations) : null,
    preferred_types: allowedList('types', union(form.preferred_types, ai.preferred_types)),
    preferred_themes: allowedList('themes', union(form.preferred_themes, ai.preferred_themes)),
    owned_games: unionGames(form.owned_games, ai.cited_owned_games),
    games_to_replay: unionGames(form.games_to_replay, ai.cited_games_to_replay),
    games_to_try: unionGames(form.games_to_try, ai.cited_games_to_try),
    games_to_avoid: unionGames(form.games_to_avoid, ai.cited_games_to_avoid),
    personal_note: ai.personal_note || null,
    wishes_en: ai.wishes_en || null,
    field_sources: {
      preferred_mode: mode.source,
      complexity: complexity.source,
      luck: luck.source,
      max_game_duration_min: source(formDuration, textDuration),
    },
    party: $('1a. Réception de la soirée').first().json.body.party,
    vocab: vocab,                                             // pour le nœud 3a (niveaux ordonnés)
    source_text: player.text || '',
    ai_parse_ok: aiOk,
  }
};

// 8b. Relevé des tokens : une ligne par appel IA de la soirée (le prix est calculé ensuite en Python)
function readUsage(step, item, player) {
  const usage = item.json.usage || {};                                   // bloc renvoyé par LiteLLM
  return {
    step,                                                                // nom du nœud
    player,                                                              // pseudo (nœud 2a seulement)
    model: item.json.model || null,                                      // modèle réellement utilisé
    input_tokens: usage.input_tokens ?? usage.prompt_tokens ?? 0,        // embeddings : prompt_tokens
    cached_tokens: usage.input_tokens_details?.cached_tokens ?? 0,       // tokens en cache (moitié prix)
    output_tokens: usage.output_tokens ?? 0,                             // embeddings : pas de sortie
  };
}
const players = $('1d. Ajout du vocabulaire').all();                                        // même ordre que les sorties du nœud 2a
const calls = $('2a. IA : profil depuis le texte').all()
  .map((item, index) => readUsage('2a. IA : profil depuis le texte', item, players[index]?.json.nickname ?? null));
calls.push(readUsage('3b. Embedding des envies', $('3b. Embedding des envies').first(), null));
if ($('5a. IA : notes en tags').isExecuted) {                            // 5a est sauté (aiguillage 4d) quand personne n'a écrit de note
  calls.push(readUsage('5a. IA : notes en tags', $('5a. IA : notes en tags').first(), null));
}
calls.push(readUsage('8a. IA : explications', $input.first(), null));    // l'entrée directe = réponse de 8a
return [{ json: { calls } }];

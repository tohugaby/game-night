// Nœud « 6e-2a. Relevé des tokens » (Code, JavaScript, Run Once for All Items)
// But : une ligne par appel IA de la soirée (tokens lus dans le champ usage de chaque réponse).
//       Aucun prix ici : le calcul est fait en Python par 6e-2b.
// Prérequis : « Simplify Output » désactivé sur les nœuds OpenAI 3, 6c-4 et 6e-2 (sinon pas de usage).
function readUsage(step, item, player) {
  const usage = item.json.usage || {};                                   // bloc renvoyé par LiteLLM (absent si l'appel a échoué)
  return {
    step,                                                                // nom du nœud
    player,                                                              // pseudo (nœud 3 seulement)
    model: item.json.model || null,                                      // modèle réellement utilisé
    input_tokens: usage.input_tokens ?? usage.prompt_tokens ?? 0,        // embeddings : prompt_tokens
    cached_tokens: usage.input_tokens_details?.cached_tokens ?? 0,       // tokens en cache (moitié prix)
    output_tokens: usage.output_tokens ?? 0,                             // embeddings : pas de sortie
  };
}
const players = $('Merge').all();                                        // même ordre que les sorties du nœud 3
const calls = $('3. Texte -> Profil IA').all()
  .map((item, index) => readUsage('3. Texte -> Profil IA', item, players[index]?.json.nickname ?? null));
calls.push(readUsage('6a. Embedding requête', $('6a. Embedding requête').first(), null));
calls.push(readUsage('6c-4. IA notes en tags', $('6c-4. IA notes en tags').first(), null));
calls.push(readUsage('6e-2. IA explications', $input.first(), null));    // l'entrée directe = réponse de 6e-2
return [{ json: { calls } }];

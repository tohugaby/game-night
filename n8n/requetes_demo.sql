-- Requêtes à lancer EN DIRECT pendant la démo (Supabase → SQL Editor, rôle postgres).
-- Chaque requête est indépendante : sélectionne-la puis clique sur Run.

-- 1. Les 5 dernières soirées enregistrées par le workflow
select created_at,                                   -- date et heure d'enregistrement
       party_id,                                     -- identifiant de la soirée (le même que sur le site)
       players_count,                                -- nombre de joueurs
       proposed_games                                -- jeux proposés (liste)
from game_nights                                     -- la table remplie par le nœud 6f
order by created_at desc                             -- les plus récentes d'abord
limit 5;                                             -- seulement 5 lignes

-- 2. Combien de soirées, et combien d'inventions de l'IA ont été bloquées par nos contrôles ?
select count(*) as soirees,                                         -- nombre total de soirées (count(*) = len())
       coalesce(sum(invented_tags_count), 0) as tags_inventes_jetes,   -- total des tags inventés puis jetés (6c-5) ; coalesce = 0 si rien
       coalesce(sum(invented_texts_count), 0) as textes_inventes_jetes -- total des textes liés à un jeu inconnu puis jetés (6e-3)
from game_nights;                                                   -- sur toutes les soirées

-- 3. Les jeux les plus souvent proposés
select game_name,                                    -- nom du jeu
       count(*) as nb_soirees                        -- dans combien de soirées il a été proposé
from game_nights,                                    -- pour chaque soirée...
     unnest(proposed_games) as game_name             -- ...unnest déplie la liste des jeux en lignes (une ligne par jeu)
group by game_name                                   -- on regroupe les lignes par nom de jeu (comme collections.Counter)
order by nb_soirees desc                             -- les plus fréquents d'abord
limit 10;                                            -- le top 10

-- 4. Les demandes écartées d'une soirée (lecture dans le JSON de la réponse)
select night.party_id,                                            -- identifiant de la soirée
       rejected.item->>'nickname' as joueur,                      -- pseudo du joueur (->> = lire une clé en texte)
       rejected.item->>'message' as message                       -- message expliquant le refus
from game_nights as night,                                        -- « night » = la soirée de la ligne en cours
     jsonb_array_elements(night.response->'rejected_requests') as rejected(item)  -- une ligne par demande écartée
order by night.created_at desc                                    -- les soirées récentes d'abord
limit 10;                                                         -- 10 lignes au plus

-- 5. Vue d'ensemble site + workflow (seulement si le site écrit dans Supabase, schéma « site »)
select request.party_id,                             -- identifiant de la soirée (le même dans les deux tables)
       request.status,                               -- statut vu par le site : success / error / pending
       request.duration_ms,                          -- durée de l'appel au workflow, mesurée par le site (ms)
       night.invented_tags_count,                    -- tags inventés par l'IA puis jetés
       night.proposed_games                          -- jeux proposés, d'après le workflow
from site.organizer_partyrequest as request          -- la table du site ; « request » = la demande de la ligne en cours
left join game_nights as night                       -- left join : on garde aussi les demandes sans ligne n8n (ex. timeout)
  on night.party_id = request.party_id               -- le lien : même party_id des deux côtés
order by request.created_at desc                     -- les plus récentes d'abord
limit 10;                                            -- les 10 dernières

-- 6. Coût IA par soirée (calculé en Python par le nœud 6e-2b, rangé dans metrics.ai_cost)
select night.party_id,                                                        -- identifiant de la soirée
       night.players_count,                                                   -- nombre de joueurs (un appel IA d'extraction par joueur)
       (night.metrics->'ai_cost'->>'total_usd')::numeric as cout_total_usd,   -- coût total en dollars (->> lit en texte, ::numeric convertit en nombre)
       (night.metrics->'ai_cost'->>'input_tokens')::int as tokens_entree,     -- tokens envoyés à l'IA, tous appels confondus
       (night.metrics->'ai_cost'->>'output_tokens')::int as tokens_sortie     -- tokens écrits par l'IA, tous appels confondus
from game_nights as night                                                     -- « night » = la soirée de la ligne en cours
where night.metrics ? 'ai_cost'                                               -- ? = la clé existe : on ignore les soirées d'avant le calcul du coût
order by night.created_at desc                                                -- les plus récentes d'abord
limit 10;                                                                     -- les 10 dernières

-- 7. Coût moyen d'une soirée et coût par joueur (le chiffre à montrer en démo)
select count(*) as nb_soirees,                                                                          -- nombre de soirées qui ont un coût
       round(avg((night.metrics->'ai_cost'->>'total_usd')::numeric), 6) as cout_moyen_usd,              -- coût moyen d'une soirée, arrondi à 6 décimales
       round(avg((night.metrics->'ai_cost'->>'total_usd')::numeric / night.players_count), 6) as cout_moyen_par_joueur_usd,  -- coût moyen ramené au nombre de joueurs
       round(1000 * avg((night.metrics->'ai_cost'->>'total_usd')::numeric), 2) as cout_1000_soirees_usd -- projection : coût de 1 000 soirées
from game_nights as night                                                                               -- « night » = la soirée de la ligne en cours
where night.metrics ? 'ai_cost'                                                                         -- seulement les soirées qui ont un coût
  and night.players_count > 0;                                                                          -- évite une division par zéro

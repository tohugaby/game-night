-- Migration des valeurs de classification du français vers l'anglais (décision du 8 déc.).
-- À lancer une fois dans l'éditeur SQL de Supabase, puis relancer schema.sql (nouvelle search_games).
-- Aucun embedding n'est recalculé.
begin;
alter table games
  drop constraint if exists games_complexity_check,
  drop constraint if exists games_mode_check,
  drop constraint if exists games_luck_check;

update games set
  complexity = case complexity when 'facile' then 'easy' when 'moyen' then 'medium' when 'difficile' then 'hard' else complexity end,
  mode = case mode when 'competitif' then 'competitive' when 'cooperatif' then 'cooperative' when 'mixte' then 'mixed' else mode end,
  luck = case luck when 'faible' then 'low' when 'moyen' then 'medium' when 'eleve' then 'high' else luck end,
  themes = array(select case x when 'heroic_fantasy' then 'fantasy' when 'aventure' then 'adventure' when 'science_fiction' then 'science_fiction' when 'horreur' then 'horror' when 'economie' then 'economy' when 'guerre' then 'war' when 'historique' then 'historical' when 'civilisation' then 'civilization' when 'nature' then 'nature' when 'enquete' then 'mystery' when 'humour' then 'humor' when 'ambiance' then 'party' else x end from unnest(themes) x),
  types = array(select case x when 'strategie' then 'strategy' when 'thematique' then 'thematic' when 'familial' then 'family' when 'ambiance' then 'party' when 'abstrait' then 'abstract' when 'guerre' then 'wargame' when 'enfants' then 'children' when 'jeu_de_cartes_evolutif' then 'customizable_card_game' else x end from unnest(types) x);

alter table games
  add constraint games_complexity_check check (complexity in ('easy','medium','hard')),
  add constraint games_mode_check check (mode in ('competitive','cooperative','mixed')),
  add constraint games_luck_check check (luck in ('low','medium','high'));
commit;

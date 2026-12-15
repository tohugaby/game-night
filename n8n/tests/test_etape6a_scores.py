"""Nœud « 6a. Calcul des scores » : doublons d'édition, grille de notation, classement."""
import unittest

from n8n_runner import run_node


def game(bgg_id, name, **fields):
    """Candidat tel que 4c / 5b le préparent."""
    candidate = {"bgg_id": bgg_id, "name": name, "mode": None, "themes": [], "categories": [], "mechanics": [],
                 "bgg_rating": 7.0, "cited_by": []}
    candidate.update(fields)
    return candidate


def player(nickname, **fields):
    profile = {"nickname": nickname, "preferred_mode": None, "preferred_themes": []}
    profile.update(fields)
    return profile


def scores(candidates, players, organizer_tags=None, personal_tags=None):
    dossier = {"party_id": "soiree-test", "players": players, "candidates": candidates,
               "organizer_note_tags": organizer_tags or [], "personal_note_tags": personal_tags or {}}
    [result] = run_node("etape6a_scores.py", [dossier])
    return result


def score_of(result, bgg_id, nickname):
    return next(g for g in result["candidates"] if g["bgg_id"] == bgg_id)["player_scores"][nickname]


class GrilleTest(unittest.TestCase):
    def test_base_5(self):
        result = scores([game(1, "Neutre")], [player("Tom")])
        self.assertEqual(score_of(result, 1, "Tom"), 5)
        self.assertEqual(result["candidates"][0]["group_score"], 5)

    def test_mode(self):
        games = [game(1, "Coop", mode="cooperative"), game(2, "Equipes", mode="mixed"), game(3, "Duel", mode="competitive")]
        result = scores(games, [player("Tom", preferred_mode="cooperative")])
        self.assertEqual(score_of(result, 1, "Tom"), 7)     # mode identique : +2
        self.assertEqual(score_of(result, 2, "Tom"), 6)     # équipes pour un amateur de coop : +1
        self.assertEqual(score_of(result, 3, "Tom"), 4)     # modes opposés : -1

    def test_themes_plafonnes_a_plus_2(self):
        games = [game(1, "Un", themes=["fantasy"]), game(2, "Trois", themes=["fantasy", "horror", "space"])]
        result = scores(games, [player("Tom", preferred_themes=["fantasy", "horror", "space"])])
        self.assertEqual(score_of(result, 1, "Tom"), 6)
        self.assertEqual(score_of(result, 2, "Tom"), 7)

    def test_tags_organisateur_sans_casse_et_mot_contenu(self):
        games = [game(1, "Dessin", mechanics=["Line Drawing", "Real-time"], categories=["Party Game"])]
        result = scores(games, [player("Tom"), player("Luc")], organizer_tags=["drawing", "Real-Time", "party game"])
        self.assertEqual(score_of(result, 1, "Tom"), 7)     # 3 tags trouvés mais plafond +2
        self.assertEqual(score_of(result, 1, "Luc"), 7)     # vaut pour tous les joueurs
        self.assertEqual(result["candidates"][0]["organizer_matches"], ["drawing", "real-time", "party game"])

    def test_note_perso_pour_ce_joueur_seulement(self):
        result = scores([game(1, "Commerce", mechanics=["Trading"])], [player("Tom"), player("Luc")],
                        personal_tags={"Tom": ["trading"]})
        self.assertEqual(score_of(result, 1, "Tom"), 7)
        self.assertEqual(score_of(result, 1, "Luc"), 5)

    def test_jeux_cites(self):
        games = [game(1, "A rejouer", cited_by=[{"player": "Tom", "list": "games_to_replay"}]),
                 game(2, "Possede", cited_by=[{"player": "Luc", "list": "owned_games"}])]
        result = scores(games, [player("Tom"), player("Luc")])
        self.assertEqual(score_of(result, 1, "Tom"), 7)     # cité à rejouer par Tom : +2 pour Tom
        self.assertEqual(score_of(result, 1, "Luc"), 5)
        self.assertEqual(score_of(result, 2, "Tom"), 6)     # possédé par quelqu'un : +1 pour tous
        self.assertEqual(score_of(result, 2, "Luc"), 6)

    def test_note_bornee_entre_0_et_10(self):
        cited = [{"player": "Tom", "list": "games_to_try"}, {"player": "Tom", "list": "owned_games"}]
        top = game(1, "Tout", mode="cooperative", themes=["fantasy", "horror"], mechanics=["Trading", "Drawing"],
                   cited_by=cited)
        result = scores([top], [player("Tom", preferred_mode="cooperative", preferred_themes=["fantasy", "horror"])],
                        organizer_tags=["trading", "drawing"], personal_tags={"Tom": ["trading"]})
        self.assertEqual(score_of(result, 1, "Tom"), 10)    # 5 + 2 + 2 + 2 + 2 + 2 + 1 = 16, ramené à 10


class DoublonsEtClassementTest(unittest.TestCase):
    def test_doublon_edition_retire(self):
        games = [game(2, "Telestrations: 12 Player Party Pack"), game(1, "Telestrations")]
        result = scores(games, [player("Tom")])
        self.assertEqual([g["bgg_id"] for g in result["candidates"]], [1])
        self.assertEqual(result["duplicates_removed"],
                         [{"bgg_id": 2, "name": "Telestrations: 12 Player Party Pack", "kept_bgg_id": 1}])

    def test_jeu_cite_jamais_retire_et_prioritaire(self):
        cited = [{"player": "Tom", "list": "owned_games"}]
        games = [game(1, "Dune (2019)"), game(2, "Dune: Imperium", cited_by=cited), game(3, "Dune", cited_by=cited)]
        result = scores(games, [player("Tom")])
        kept = sorted(g["bgg_id"] for g in result["candidates"])
        self.assertEqual(kept, [2, 3])                        # le jeu non cité part, les deux cités restent
        self.assertEqual(result["duplicates_removed"][0]["bgg_id"], 1)

    def test_classement_par_moyenne_du_groupe(self):
        players = [player("Tom", preferred_mode="cooperative"), player("Luc", preferred_mode="cooperative")]
        games = [game(1, "Neutre"), game(2, "Coop", mode="cooperative")]
        result = scores(games, players)
        self.assertEqual([g["bgg_id"] for g in result["candidates"]], [2, 1])
        self.assertEqual(result["candidates"][0]["group_score"], 7)

    def test_egalite_departagee_par_le_joueur_le_moins_content(self):
        players = [player("Tom", preferred_themes=["fantasy"]), player("Luc", preferred_themes=["fantasy"])]
        games = [
            game(1, "Clivant", cited_by=[{"player": "Tom", "list": "games_to_replay"}]),  # Tom 7, Luc 5 : moyenne 6, min 5
            game(2, "Consensuel", themes=["fantasy"]),                                   # Tom 6, Luc 6 : moyenne 6, min 6
        ]
        result = scores(games, players)
        self.assertEqual([g["bgg_id"] for g in result["candidates"]], [2, 1])
        self.assertEqual(result["candidates"][1]["min_player_score"], 5)

    def test_puis_par_similarite_et_pas_par_popularite(self):
        games = [game(1, "Tres connu, loin des envies", bgg_rating=8.5, similarity=0.41),
                 game(2, "Moins connu, proche des envies", bgg_rating=6.1, similarity=0.58)]
        result = scores(games, [player("Tom")])
        self.assertEqual([g["bgg_id"] for g in result["candidates"]], [2, 1])

    def test_similarite_ne_change_pas_la_grille(self):
        games = [game(1, "Coop", mode="cooperative", similarity=0.30), game(2, "Proche", similarity=0.90)]
        result = scores(games, [player("Tom", preferred_mode="cooperative")])
        self.assertEqual([g["bgg_id"] for g in result["candidates"]], [1, 2])   # 7 contre 5 : la grille passe avant
        self.assertEqual(score_of(result, 2, "Tom"), 5)

    def test_jeu_cite_sans_similarite_passe_apres_a_egalite(self):
        games = [game(1, "Cite hors recherche", bgg_rating=9.0), game(2, "Trouve par la recherche", similarity=0.35)]
        result = scores(games, [player("Tom")])
        self.assertEqual([g["bgg_id"] for g in result["candidates"]], [2, 1])

    def test_sans_similarite_puis_par_note_bgg(self):
        result = scores([game(1, "Moins bien note", bgg_rating=6.1), game(2, "Mieux note", bgg_rating=8.5)],
                        [player("Tom")])
        self.assertEqual([g["bgg_id"] for g in result["candidates"]], [2, 1])

if __name__ == "__main__":
    unittest.main()

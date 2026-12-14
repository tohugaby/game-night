"""Nœud « 3a. Synthèse des critères » : filtres stricts et préférences du groupe."""
import unittest

from n8n_runner import run_node

VOCAB = {
    "complexity": ["easy", "medium", "hard"],   # du plus bas au plus haut (sort_order de la table vocabulary)
    "luck": ["low", "medium", "high"],
}
PARTY = {"party_id": "soiree-test", "date": "2026-12-12", "start_time": "20:00", "end_time": "23:30",
         "organizer_note": "grande table"}


def player(nickname, **fields):
    """Profil fusionné tel que le nœud 2b le produit (party et vocab recopiés dans chaque joueur)."""
    profile = {
        "nickname": nickname, "age": 30, "experience": None, "preferred_mode": None,
        "complexity": None, "luck": None, "max_game_duration_min": None,
        "preferred_types": [], "preferred_themes": [],
        "owned_games": [], "games_to_replay": [], "games_to_try": [], "games_to_avoid": [],
        "personal_note": None, "wishes_en": None,
        "party": PARTY, "vocab": VOCAB,
    }
    profile.update(fields)
    return profile


def synthese(*players, party=None):
    if party is not None:
        for p in players:
            p["party"] = party
    [result] = run_node("etape3a_synthese.py", list(players))
    return result


class DureeSoireeTest(unittest.TestCase):
    def test_duree_simple(self):
        self.assertEqual(synthese(player("Tom"))["total_duration_min"], 210)     # 20:00 -> 23:30

    def test_passage_de_minuit(self):
        party = dict(PARTY, start_time="21:00", end_time="01:00")
        self.assertEqual(synthese(player("Tom"), party=party)["total_duration_min"], 240)

    def test_sans_horaires(self):
        party = dict(PARTY, start_time=None, end_time=None)
        result = synthese(player("Tom", max_game_duration_min=60), party=party)
        self.assertIsNone(result["total_duration_min"])
        self.assertEqual(result["hard_filters"]["p_max_duration"], 60)


class FiltresStrictsTest(unittest.TestCase):
    def test_duree_max_la_plus_restrictive(self):
        result = synthese(player("Tom", max_game_duration_min=90), player("Luc", max_game_duration_min=45))
        self.assertEqual(result["hard_filters"]["p_max_duration"], 45)

    def test_duree_max_bornee_par_la_soiree(self):
        party = dict(PARTY, start_time="20:00", end_time="21:00")
        result = synthese(player("Tom", max_game_duration_min=90), party=party)
        self.assertEqual(result["hard_filters"]["p_max_duration"], 60)

    def test_age_du_plus_jeune(self):
        result = synthese(player("Tom", age=44), player("Nuno", age=13), player("Giao", age=None))
        self.assertEqual(result["hard_filters"]["p_min_age"], 13)
        self.assertEqual(result["hard_filters"]["p_players"], 3)

    def test_complexite_plafond_au_niveau_le_plus_bas(self):
        result = synthese(player("Tom", complexity="hard"), player("Luc", complexity="medium"), player("Giao"))
        self.assertEqual(result["hard_filters"]["p_complexities"], ["easy", "medium"])

    def test_complexite_hors_vocabulaire_ignoree(self):
        result = synthese(player("Tom", complexity="extreme"))
        self.assertIsNone(result["hard_filters"]["p_complexities"])

    def test_hasard(self):
        self.assertIsNone(synthese(player("Tom"))["hard_filters"]["p_max_luck"])
        result = synthese(player("Tom", luck="high"), player("Luc", luck="low"))
        self.assertEqual(result["hard_filters"]["p_max_luck"], "low")

    def test_jeux_a_eviter_exclus_par_bgg_id(self):
        result = synthese(
            player("Tom", games_to_avoid=[{"bgg_id": 13, "name": "Catan"}, {"bgg_id": None, "name": "Inconnu"}]),
            player("Luc", games_to_avoid=[{"bgg_id": 13, "name": "Catan"}, {"bgg_id": 9209, "name": "Ticket to Ride"}]),
        )
        self.assertEqual(result["hard_filters"]["p_exclude_ids"], [13, 9209])


class PreferencesTest(unittest.TestCase):
    def test_modes_comptes_avec_indifferent_par_defaut(self):
        result = synthese(player("Tom", preferred_mode="cooperative"), player("Luc", preferred_mode="cooperative"),
                          player("Giao"))
        self.assertEqual(result["group_preferences"]["mode"], {"cooperative": 2, "indifferent": 1})

    def test_themes_tries_par_popularite(self):
        result = synthese(player("Tom", preferred_themes=["fantasy"]),
                          player("Luc", preferred_themes=["horror", "fantasy"]))
        self.assertEqual(result["p_themes"], ["fantasy", "horror"])
        self.assertEqual(result["group_preferences"]["themes"][0], {"theme": "fantasy", "players_interested": 2})

    def test_jeux_cites_regroupes_sans_doublon(self):
        result = synthese(
            player("Tom", owned_games=[{"bgg_id": 13, "name": "Catan"}]),
            player("Luc", owned_games=[{"bgg_id": 13, "name": "Catan"}, {"bgg_id": None, "name": "Dixit"}]),
            player("Giao", owned_games=[{"bgg_id": None, "name": "DIXIT"}]),
        )
        self.assertEqual(result["owned_games"], [
            {"bgg_id": 13, "name": "Catan", "players": ["Tom", "Luc"]},
            {"bgg_id": None, "name": "Dixit", "players": ["Luc", "Giao"]},
        ])

    def test_requete_rag(self):
        self.assertEqual(synthese(player("Tom"))["rag_query_en"], "fun board game for a game night")
        result = synthese(player("Tom", wishes_en="coop"), player("Luc", wishes_en="coop"), player("Giao", wishes_en="trading"))
        self.assertEqual(result["rag_query_en"], "coop; trading")

    def test_party_et_vocab_retires_des_joueurs(self):
        result = synthese(player("Tom"))
        self.assertEqual(result["party"], PARTY)
        self.assertNotIn("party", result["players"][0])
        self.assertNotIn("vocab", result["players"][0])


if __name__ == "__main__":
    unittest.main()

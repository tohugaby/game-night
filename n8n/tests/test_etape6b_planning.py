"""Nœud « 6b. Planning de la soirée » : propositions, horaires, pause, messages des jeux refusés."""
import unittest

from n8n_runner import run_node

PLAYERS = [{"nickname": "Tom"}, {"nickname": "Luc"}]


def game(bgg_id, name, play_min=60, tom=5, luc=5, cited_by=None, min_duration=None):
    """Jeu classé par 6a (la liste des candidats arrive déjà triée du meilleur au moins bon)."""
    return {"bgg_id": bgg_id, "name": name, "max_duration_min": play_min, "min_duration_min": min_duration,
            "cited_by": cited_by or [], "player_scores": {"Tom": tom, "Luc": luc},
            "group_score": (tom + luc) / 2}


def planning(candidates, start="20:00", total=210, players=None, rejected_cited=None, unknown_cited=None):
    dossier = {"party_id": "soiree-test", "start_time": start, "total_duration_min": total,
               "players": players or PLAYERS, "candidates": candidates,
               "rejected_cited": rejected_cited or [], "unknown_cited": unknown_cited or [],
               "duplicates_removed": [], "ai_check": {"ai_parse_ok": True}, "organizer_note": "grande table"}
    [result] = run_node("etape6b_planning.py", [dossier])
    return result


def ids(proposal):
    return [g["bgg_id"] for g in proposal["games"]]


class DureesTest(unittest.TestCase):
    def test_remplissage_dans_le_budget_avec_pause(self):
        # Soirée de 210 min > 150 : pause de 15 min, budget 195. Un jeu nouveau de 60 min = 10 + 60 + 5 = 75 min.
        result = planning([game(1, "A"), game(2, "B"), game(3, "C")])
        self.assertEqual(ids(result["proposals"][0]), [1, 2])     # 150 min ; un 3e jeu ferait 225 > 195

    def test_soiree_courte_sans_pause(self):
        # 150 min pile : pas de pause, budget 150 -> deux jeux de 75 min tiennent
        result = planning([game(1, "A"), game(2, "B")], total=150)
        self.assertEqual(ids(result["proposals"][0]), [1, 2])
        labels = [line["label"] for line in result["proposals"][0]["schedule"]]
        self.assertNotIn("Pause", labels)

    def test_duree_par_defaut_et_duree_min(self):
        sans_duree = game(1, "Sans duree", play_min=None)
        duree_min = game(2, "Duree min", play_min=None, min_duration=20)
        cards = planning([sans_duree, duree_min])["proposals"][0]["games"]
        self.assertEqual((cards[0]["duration_min"], cards[0]["duration_estimated"]), (30, True))
        self.assertEqual((cards[1]["duration_min"], cards[1]["duration_estimated"]), (20, False))

    def test_regles_plus_courtes_pour_un_jeu_cite(self):
        cite = game(1, "Connu", cited_by=[{"player": "Luc", "list": "owned_games"}])
        card = planning([cite])["proposals"][0]["games"][0]
        self.assertEqual(card["rules_explanation_min"], 5)
        self.assertEqual(card["owned_by"], ["Luc"])
        self.assertEqual(card["bgg_url"], "https://boardgamegeek.com/boardgame/1")


class HorairesTest(unittest.TestCase):
    def test_jeu_le_plus_court_d_abord_puis_pause_au_milieu(self):
        result = planning([game(1, "Long", play_min=60), game(2, "Court", play_min=30), game(3, "Moyen", play_min=45)])
        schedule = [(line["start"], line["end"], line["label"]) for line in result["proposals"][0]["schedule"]]
        self.assertEqual(schedule, [
            ("20:00", "20:10", "Explication des règles : Court"),
            ("20:10", "20:40", "Partie de Court"),
            ("20:45", "20:55", "Explication des règles : Long"),
            ("20:55", "21:55", "Partie de Long"),
            ("22:00", "22:15", "Pause"),                          # 120 min écoulées >= moitié de 210
            ("22:15", "22:25", "Explication des règles : Moyen"),
            ("22:25", "23:10", "Partie de Moyen"),
        ])

    def test_passage_de_minuit(self):
        result = planning([game(1, "Tard")], start="23:00", total=120)
        last = result["proposals"][0]["schedule"][-1]
        self.assertEqual((last["start"], last["end"]), ("23:10", "00:10"))


class PropositionsTest(unittest.TestCase):
    def test_propositions_identiques_sautees(self):
        games = [game(1, "A", tom=7, luc=9), game(2, "B", tom=6, luc=8),
                 game(3, "C", tom=9, luc=3), game(4, "D", tom=4, luc=10)]
        result = planning(games)
        titles = [p["title"] for p in result["proposals"]]
        # Plan B (C, D) est identique au « coup de cœur » : il n'apparaît pas
        self.assertEqual(titles, ["Le meilleur pour tout le groupe", "Chacun son coup de cœur"])
        self.assertEqual(ids(result["proposals"][1]), [3, 4])
        self.assertEqual([p["rank"] for p in result["proposals"]], [1, 2])

    def test_jeux_de_la_table_et_trois_propositions_au_maximum(self):
        owned = [{"player": "Luc", "list": "owned_games"}]
        games = [game(1, "A", tom=7, luc=9), game(2, "B", tom=6, luc=8),
                 game(3, "C", tom=9, luc=3), game(5, "E", tom=5, luc=6, cited_by=owned)]
        result = planning(games)
        self.assertEqual([p["title"] for p in result["proposals"]],
                         ["Le meilleur pour tout le groupe", "Chacun son coup de cœur", "Avec les jeux de la table"])
        self.assertEqual(ids(result["proposals"][2]), [5, 1])     # le jeu apporté d'abord, puis le classement

    def test_joueurs_contents_et_sans_coup_de_coeur(self):
        result = planning([game(1, "A", tom=8, luc=4)])
        proposal = result["proposals"][0]
        self.assertEqual(proposal["games"][0]["players_satisfied"], ["Tom"])
        self.assertEqual(proposal["games"][0]["player_scores"], {"Tom": 8, "Luc": 4})  # note de chaque joueur, pour les cartes du site
        self.assertEqual(proposal["players_without_favorite"], ["Luc"])

    def test_aucun_jeu(self):
        self.assertEqual(planning([])["proposals"], [])


class SortieTest(unittest.TestCase):
    def test_messages_des_jeux_refuses_et_inconnus(self):
        rejected = [{"bgg_id": 233078, "name": "Twilight Imperium", "blocked_by": ["duration", "complexity"],
                     "cited_by": [{"player": "Tom", "list": "games_to_try"}, {"player": "Luc", "list": "owned_games"},
                                  {"player": "Tom", "list": "owned_games"}]}]
        unknown = [{"name": "Jeu Maison", "list": "games_to_try", "players": ["Luc"]}]
        result = planning([game(1, "A")], rejected_cited=rejected, unknown_cited=unknown)
        self.assertEqual(result["rejected_requests"], [
            {"nickname": "Luc", "message": "Pas de Twilight Imperium ce soir : une partie est trop longue pour ce soir, "
                                           "il est plus complexe que le niveau demandé."},
            {"nickname": "Tom", "message": "Pas de Twilight Imperium ce soir : une partie est trop longue pour ce soir, "
                                           "il est plus complexe que le niveau demandé."},
            {"nickname": "Luc", "message": "Jeu Maison est introuvable dans notre base de jeux : il n'a pas pu être proposé."},
        ])

    def test_champs_transmis_au_site(self):
        result = planning([game(1, "A")])
        self.assertEqual(result["party_id"], "soiree-test")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["organizer_note"], "grande table")
        self.assertIsNone(result["proposals"][0]["reason"])       # écrite ensuite par l'IA (8a)


if __name__ == "__main__":
    unittest.main()


class AucunePropositionTest(unittest.TestCase):
    def test_aucun_candidat(self):
        result = planning([])
        self.assertEqual(result["proposals"], [])
        self.assertIn("Assouplissez un critère", result["message"])

    def test_jeux_trop_longs_pour_la_soiree(self):
        # Soirée de 60 min, jeu de 90 min : 10 + 90 + 5 = 105 min > 60
        result = planning([game(1, "Fleuve", play_min=90)], total=60)
        self.assertEqual(result["proposals"], [])
        self.assertIn("Fleuve, demande 105 min", result["message"])
        self.assertIn("60 min de jeu disponibles", result["message"])

    def test_pas_de_message_quand_il_y_a_des_propositions(self):
        self.assertIsNone(planning([game(1, "A")])["message"])

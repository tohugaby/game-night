"""Nœud « 8c. Calcul du coût IA » : grille de prix appliquée aux tokens relevés par 8b."""
import unittest

from n8n_runner import run_node


def call(step, model, input_tokens, output_tokens, cached_tokens=0, player=None):
    """Une ligne produite par 8b (même forme que dans n8n)."""
    return {"step": step, "player": player, "model": model, "input_tokens": input_tokens,
            "cached_tokens": cached_tokens, "output_tokens": output_tokens}


def cost(calls):
    [result] = run_node("etape8c_cout_ia.py", [{"calls": calls}])
    return result["ai_cost"]


class CoutIaTest(unittest.TestCase):
    def test_soiree_mesuree_le_14_decembre(self):
        """Chiffres réels relevés par Tom (4 joueurs) : 0,001695 $ au total."""
        calls = [
            call("2a. IA : profil depuis le texte", "openai/gpt-4o-mini", 1000, 150, player="Tom"),
            call("2a. IA : profil depuis le texte", "openai/gpt-4o-mini", 1003, 128, player="Luc"),
            call("2a. IA : profil depuis le texte", "openai/gpt-4o-mini", 1006, 136, player="Alexis"),
            call("2a. IA : profil depuis le texte", "openai/gpt-4o-mini", 1048, 152, cached_tokens=1024, player="Giao"),
            call("3b. Embedding des envies", "openai/text-embedding-3-small", 81, 0),
            call("5a. IA : notes en tags", "openai/gpt-4o-mini", 582, 53),
            call("8a. IA : explications", "openai/gpt-4o-mini", 2541, 537),
        ]
        result = cost(calls)
        self.assertEqual(result["total_usd"], 0.001695)
        self.assertEqual(result["input_tokens"], 7261)
        self.assertEqual(result["output_tokens"], 1156)
        self.assertEqual(result["unknown_models"], [])
        self.assertEqual(result["calls"][0]["model"], "gpt-4o-mini")      # préfixe « openai/ » retiré

    def test_tokens_en_cache_a_moitie_prix(self):
        # 1 000 tokens d'entrée dont 1 000 en cache : 1 000 x 0,075 $ / million
        [line] = cost([call("3", "openai/gpt-4o-mini", 1000, 0, cached_tokens=1000)])["calls"]
        self.assertAlmostEqual(line["cost_usd"], 0.000075)

    def test_modele_inconnu_signale_sans_planter(self):
        result = cost([call("3", "openai/gpt-5", 1000, 100), call("3b", "text-embedding-3-small", 1000, 0)])
        self.assertIsNone(result["calls"][0]["cost_usd"])
        self.assertEqual(result["unknown_models"], ["gpt-5"])
        self.assertAlmostEqual(result["total_usd"], 0.00002)              # seul l'embedding est compté


if __name__ == "__main__":
    unittest.main()

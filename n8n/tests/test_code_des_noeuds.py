"""Le code testé est bien celui du workflow, et il respecte les règles de l'instance Jedha."""
import unittest

from n8n_runner import imports_in, read_node_code, run_node, workflow_python_nodes

# Nom du nœud dans n8n -> fichier de référence dans n8n/
PYTHON_NODES = {
    "5. Synthèse Critères Soirée": "etape5_synthese.py",
    "6c-6. Calcul des scores": "etape6c6_scores.py",
    "6d. Planning soirée": "etape6d_planning.py",
    "6e-2b. Calcul du coût IA": "etape6e2b_cout_ia.py",
}


class CodeDesNoeudsTest(unittest.TestCase):
    def test_tous_les_noeuds_python_du_workflow_sont_testes(self):
        self.assertEqual(set(workflow_python_nodes()), set(PYTHON_NODES))

    def test_fichiers_identiques_au_workflow(self):
        """Le workflow exporté fait foi : chaque fichier .py doit contenir exactement le code du nœud."""
        nodes = workflow_python_nodes()
        for node_name, file_name in PYTHON_NODES.items():
            with self.subTest(node=node_name):
                self.assertEqual(read_node_code(file_name).strip(), nodes[node_name].strip(),
                                 f"{file_name} diffère du nœud « {node_name} » de workflow_game_night.json : "
                                 "recopier le code du nœud dans le fichier (ou réexporter le workflow)")

    def test_aucun_import(self):
        """L'instance Jedha refuse tout import, même de la bibliothèque standard."""
        for file_name in PYTHON_NODES.values():
            with self.subTest(file=file_name):
                self.assertEqual(imports_in(read_node_code(file_name)), [],
                                 f"{file_name} contient un import (lignes indiquées), refusé par n8n Jedha")

    def test_le_harnais_refuse_les_imports_comme_n8n(self):
        """Contrôle du harnais lui-même : un import caché (ex. __import__) échoue aussi."""
        import n8n_runner
        original = n8n_runner.read_node_code
        n8n_runner.read_node_code = lambda _: 'm = __import__("math")\nreturn [{"json": {}}]'
        try:
            with self.assertRaises(ImportError):
                run_node("faux_noeud.py", [{}])
        finally:
            n8n_runner.read_node_code = original


if __name__ == "__main__":
    unittest.main()

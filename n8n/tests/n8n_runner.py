"""Exécute le code d'un nœud Code Python de n8n, tel quel, en dehors de n8n.

Le nœud Python natif de n8n (instance Jedha) :
- fournit la liste des éléments d'entrée dans la variable `_items` ;
- accepte un `return` au niveau principal du code (n8n l'enveloppe dans une fonction) ;
- refuse TOUS les imports (« Allowed stdlib modules: none »).

On reproduit ces trois règles : le fichier .py du dossier n8n/ est lu sans aucune modification,
placé dans une fonction `_n8n_node(_items)`, puis exécuté avec un `__import__` qui refuse tout.
Le code testé est donc exactement celui qui est collé dans n8n.
"""
import ast
import builtins
import copy
import json
import textwrap
from pathlib import Path

N8N_DIR = Path(__file__).resolve().parent.parent          # dossier n8n/
WORKFLOW_FILE = N8N_DIR / "workflow_game_night.json"      # export du workflow : il fait foi


def _no_import(name, *args, **kwargs):
    raise ImportError(f"import de « {name} » refusé : l'instance n8n Jedha n'autorise aucun module")


# Fonctions de base de Python, sauf l'import (comme sur l'instance Jedha)
SAFE_BUILTINS = dict(vars(builtins), __import__=_no_import)


def read_node_code(file_name):
    """Code du nœud, tel qu'il est dans le fichier n8n/<file_name>."""
    return (N8N_DIR / file_name).read_text(encoding="utf-8")


def workflow_python_nodes():
    """{nom du nœud: code Python} pour chaque nœud Code Python du workflow exporté."""
    workflow = json.loads(WORKFLOW_FILE.read_text(encoding="utf-8"))
    return {node["name"]: node["parameters"]["pythonCode"]
            for node in workflow["nodes"]
            if node["type"].endswith(".code") and "pythonCode" in node.get("parameters", {})}


def wrap(code):
    """Place le code du nœud dans une fonction, comme le fait n8n (le `return` final devient valide)."""
    return "def _n8n_node(_items):\n" + textwrap.indent(code, "    ") + "\n"


def imports_in(code):
    """Liste des lignes `import` / `from ... import` trouvées dans le code (doit rester vide)."""
    tree = ast.parse(wrap(code))
    return [node.lineno - 1 for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))]


def run_node(file_name, items_json):
    """Exécute le nœud avec ces éléments d'entrée (liste de dicts `json`) et renvoie la liste des `json` en sortie.

    Les données d'entrée sont copiées : un test ne peut pas modifier les données d'un autre.
    On vérifie aussi le format attendu par n8n : une liste d'éléments {"json": ...}, convertible en JSON.
    """
    items = [{"json": copy.deepcopy(item)} for item in items_json]
    namespace = {"__builtins__": SAFE_BUILTINS}
    exec(compile(wrap(read_node_code(file_name)), file_name, "exec"), namespace)
    output = namespace["_n8n_node"](items)
    assert isinstance(output, list), "le nœud doit renvoyer une liste d'éléments"
    for element in output:
        assert set(element) == {"json"}, "chaque élément doit être de la forme {'json': {...}}"
    json.dumps(output)                       # n8n doit pouvoir sérialiser la sortie (pas d'ensemble, pas d'objet Python)
    return [element["json"] for element in output]

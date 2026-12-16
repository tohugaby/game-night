import json
import tempfile
from io import StringIO
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from organizer.models import ExtractionMeasure


def result_file(folder, name, score, per_run=(0.75, 0.80)):
    """Fichier au format de eval/extraction/evaluer_extraction.py (réduit aux champs utiles)."""
    field = {"accuracy": 0.95, "guessed": 1, "missed": 0}
    metrics = {"players": 66, "json_invalid": 0, "profiles_fully_correct": score,
               "preferred_mode": field, "complexity": field, "luck": field, "max_game_duration_min": field,
               "preferred_types": {"f1": 0.5}, "preferred_themes": {"f1": 0.7}, "all_games": {"f1": 0.91}}
    path = Path(folder) / name
    path.write_text(json.dumps({
        "settings": {"model": "openai/gpt-4o-mini", "temperature": 0.2, "schema": False, "runs": len(per_run)},
        "metrics": metrics,
        "metrics_per_run": [dict(metrics, profiles_fully_correct=s) for s in per_run],
        "errors": [],
    }), encoding="utf-8")
    return path


class ImportCommandTests(TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()

    def test_import_folder_then_label_then_reimport_keeps_label(self):
        result_file(self.folder, "2026-12-11_1000_t0.2.json", 0.58)
        path = result_file(self.folder, "2026-12-15_0251_t0.2.json", 0.773)
        call_command("import_measurements", self.folder, stdout=StringIO())
        self.assertEqual(ExtractionMeasure.objects.count(), 2)
        old, new = ExtractionMeasure.objects.all()
        self.assertEqual(old.ground_truth, "old")  # avant la vérité terrain fusionnée du 14 déc.
        self.assertEqual(new.ground_truth, "merged")
        self.assertEqual(new.label, "15/12 02:51, t 0,2")
        self.assertEqual(timezone.localtime(new.measured_at).hour, 2)  # heure du nom de fichier, en heure de Paris

        call_command("import_measurements", str(path), "--label", "v2", "--note", "prompt actuel", stdout=StringIO())
        call_command("import_measurements", str(path), stdout=StringIO())
        new.refresh_from_db()
        self.assertEqual((new.label, new.note), ("v2", "prompt actuel"))
        self.assertEqual(ExtractionMeasure.objects.count(), 2)

    def test_skips_files_that_are_not_measures(self):
        (Path(self.folder) / "autre.json").write_text("{}", encoding="utf-8")
        err = StringIO()
        call_command("import_measurements", self.folder, stdout=StringIO(), stderr=err)
        self.assertIn("Ignoré", err.getvalue())
        self.assertFalse(ExtractionMeasure.objects.exists())


class ReliabilityPageTests(TestCase):
    def setUp(self):
        self.url = reverse("organizer:reliability")

    def test_reserved_to_team(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_empty_then_chart_and_table(self):
        self.client.force_login(User.objects.create_user("tom"))
        self.assertContains(self.client.get(self.url), "import_measurements")
        folder = tempfile.mkdtemp()
        result_file(folder, "2026-12-14_2300_t0.2.json", 0.672)
        result_file(folder, "2026-12-15_0251_t0.2.json", 0.773, per_run=(0.758, 0.788, 0.773))
        call_command("import_measurements", folder, stdout=StringIO())
        response = self.client.get(self.url)
        self.assertContains(response, "<svg", html=False)
        self.assertContains(response, "67,2 %")
        self.assertContains(response, "77,3 %")
        self.assertContains(response, "75,8 % à 78,8 %")  # écart entre les passages, dans l'infobulle
        self.assertContains(response, "Annotateurs humains : 89 %")
        self.assertContains(response, "Univers (F1)")


class ReliabilityHelpTests(TestCase):
    def test_each_label_has_an_explanation(self):
        self.client.force_login(User.objects.create_user("tom"))
        folder = tempfile.mkdtemp()
        result_file(folder, "2026-12-15_0251_t0.2.json", 0.773)
        call_command("import_measurements", folder, stdout=StringIO())
        response = self.client.get(reverse("organizer:reliability"))
        # 10 lignes de métriques + réglages + en-têtes « Champ » et « Humains »
        self.assertContains(response, 'role="tooltip"', count=13)
        self.assertContains(response, "Champs remplis par l&#x27;IA alors que le texte n&#x27;en disait rien")

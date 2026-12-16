"""Charge les fichiers de mesure E1 (eval/extraction/resultats/*.json) dans la base du site.

Exemples (depuis la racine du dépôt) :
    python manage.py import_measurements                                   # tout le dossier resultats/
    python manage.py import_measurements eval/extraction/resultats/2026-12-15_0251_t0.2.json --label "v2"
    python manage.py import_measurements fichier.json --label "Prompt d'origine" --note "ancienne vérité terrain"

Réimporter un fichier met ses chiffres à jour sans changer son libellé (sauf si --label est donné).
"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from organizer.evaluation import default_label, read_result_file
from organizer.models import ExtractionMeasure

DEFAULT_DIR = Path(settings.BASE_DIR) / "eval" / "extraction" / "resultats"


class Command(BaseCommand):
    help = "Importe des fichiers de mesure E1 (fiabilité de l'extraction des profils) pour la page Fiabilité."

    def add_arguments(self, parser):
        parser.add_argument("paths", nargs="*", help=f"fichiers ou dossiers .json (défaut : {DEFAULT_DIR})")
        parser.add_argument("--label", help="libellé affiché, ex. « Prompt d'origine », « v1 », « v2 »")
        parser.add_argument("--note", help="remarque affichée au survol et sous le tableau")
        parser.add_argument("--ground-truth", choices=["merged", "old"],
                            help="vérité terrain : merged = fusionnée (défaut dès le 14 déc.), old = ancienne")

    def handle(self, *args, **options):
        files = []
        for raw in options["paths"] or [DEFAULT_DIR]:
            path = Path(raw)
            if path.is_dir():
                files.extend(sorted(path.glob("*.json")))
            elif path.is_file():
                files.append(path)
            else:
                raise CommandError(f"Introuvable : {path}")
        if not files:
            raise CommandError("Aucun fichier .json à importer.")
        if options["label"] and len(files) > 1:
            raise CommandError("--label ne peut servir que pour un seul fichier à la fois.")

        for path in files:
            try:
                fields = read_result_file(path)
            except (ValueError, KeyError) as exc:
                self.stderr.write(f"Ignoré (pas un fichier de mesure E1) : {path.name} ({exc})")
                continue
            if options["ground_truth"]:
                fields["ground_truth"] = options["ground_truth"]
            if options["note"] is not None:
                fields["note"] = options["note"]
            measure = ExtractionMeasure.objects.filter(file_name=path.name).first()
            created = measure is None
            if created:
                measure = ExtractionMeasure(file_name=path.name, label=options["label"] or default_label(fields))
            elif options["label"]:
                measure.label = options["label"]
            for name, value in fields.items():
                setattr(measure, name, value)
            measure.save()
            verb = "Ajoutée" if created else "Mise à jour"
            self.stdout.write(f"{verb} : {measure.label} ({path.name}) : "
                              f"{measure.profiles_fully_correct * 100:.1f} % de profils justes")

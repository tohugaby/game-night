from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

STALE_MESSAGE = "La demande n'a pas abouti (serveur redémarré pendant l'appel ?). Relancez-la."
CANCEL_MESSAGE = "Préparation annulée avant la réponse du workflow."


class PartyRequest(models.Model):
    """Une demande envoyée au workflow n8n, avec sa réponse : c'est l'archive."""

    class Status(models.TextChoices):
        PENDING = "pending", "En cours"
        SUCCESS = "success", "Réussie"
        ERROR = "error", "En erreur"
        CANCELLED = "cancelled", "Annulée"

    party_id = models.CharField("identifiant", max_length=64, unique=True)
    created_at = models.DateTimeField("créée le", auto_now_add=True, db_index=True)
    party_date = models.DateField("date de la soirée", db_index=True)
    start_time = models.TimeField("heure de début", null=True, blank=True)
    end_time = models.TimeField("heure de fin", null=True, blank=True)
    # Anciennes demandes (avant le contrat V1 du 8 déc.) : durée choisie dans une liste, mode de saisie.
    total_duration_min = models.PositiveIntegerField("temps disponible (min)", null=True, blank=True)
    input_mode = models.CharField("mode de saisie", max_length=8, blank=True)
    player_count = models.PositiveSmallIntegerField("nombre de joueurs")
    # Champs texte dénormalisés pour la recherche (SQLite ne cherche pas bien dans le JSON).
    nicknames = models.CharField("pseudos", max_length=600)
    game_names = models.TextField("jeux proposés", blank=True)
    search_text = models.TextField("textes saisis", blank=True)
    request_payload = models.JSONField("requête envoyée à n8n")
    response_payload = models.JSONField("réponse de n8n", null=True, blank=True)
    status = models.CharField("statut", max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    error_message = models.TextField("erreur", blank=True)
    duration_ms = models.PositiveIntegerField("durée de l'appel (ms)", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "demande"

    def __str__(self):
        return f"{self.party_date} – {self.nicknames}"

    @property
    def players(self):
        return self.request_payload.get("players", [])

    @classmethod
    def expire_stale(cls):
        """Passe en erreur les demandes restées « en cours » trop longtemps (appel perdu)."""
        limit = timezone.now() - timedelta(seconds=settings.WORKFLOW_STALE_SECONDS)
        return cls.objects.filter(status=cls.Status.PENDING, created_at__lt=limit).update(
            status=cls.Status.ERROR, error_message=STALE_MESSAGE)

    def cancel(self):
        """Annule une demande encore « en cours ». Renvoie False si elle était déjà terminée.

        L'exécution n8n n'est pas stoppée : si sa réponse arrive ensuite, elle est gardée
        pour information mais la demande reste « annulée » (voir views.run_workflow).
        """
        updated = PartyRequest.objects.filter(pk=self.pk, status=self.Status.PENDING).update(
            status=self.Status.CANCELLED, error_message=CANCEL_MESSAGE)
        self.refresh_from_db()
        return bool(updated)

    @staticmethod
    def extract_game_names(response):
        names = []
        for proposal in (response or {}).get("proposals", []) or []:
            for game in proposal.get("games", []) or []:
                name = game.get("name") if isinstance(game, dict) else None
                if name and name not in names:
                    names.append(name)
        return ", ".join(names)


class ExtractionMeasure(models.Model):
    """Une mesure E1 (fiabilité de l'extraction des profils), importée d'un fichier de
    eval/extraction/resultats/ avec « python manage.py import_measurements ». Page « Fiabilité »."""

    class GroundTruth(models.TextChoices):
        MERGED = "merged", "fusionnée (3 annotateurs, 14 déc.)"
        OLD = "old", "ancienne (1 annotateur)"

    file_name = models.CharField("fichier", max_length=120, unique=True)
    label = models.CharField("libellé", max_length=80, help_text="ex. « Prompt d'origine », « v1 », « v2 »")
    note = models.CharField("remarque", max_length=300, blank=True)
    measured_at = models.DateTimeField("mesurée le", db_index=True)
    ground_truth = models.CharField("vérité terrain", max_length=10, choices=GroundTruth.choices,
                                    default=GroundTruth.MERGED)
    model_name = models.CharField("modèle", max_length=80, blank=True)
    temperature = models.FloatField("température", null=True, blank=True)
    json_schema = models.BooleanField("json_schema strict", default=False)
    runs = models.PositiveSmallIntegerField("passages", default=1)
    players = models.PositiveSmallIntegerField("joueurs", default=0)
    profiles_fully_correct = models.FloatField("profils entièrement justes")
    metrics = models.JSONField("métriques (moyenne des passages)")
    metrics_per_run = models.JSONField("métriques par passage", default=list, blank=True)
    imported_at = models.DateTimeField("importée le", auto_now=True)

    class Meta:
        ordering = ["measured_at"]
        verbose_name = "mesure de fiabilité (E1)"
        verbose_name_plural = "mesures de fiabilité (E1)"

    def __str__(self):
        return f"{self.label} ({self.measured_at:%d/%m %H:%M})"

from django.db import models


class PartyRequest(models.Model):
    """Une demande envoyée au workflow n8n, avec sa réponse : c'est l'archive."""

    class Status(models.TextChoices):
        PENDING = "pending", "En cours"
        SUCCESS = "success", "Réussie"
        ERROR = "error", "En erreur"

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

    @staticmethod
    def extract_game_names(response):
        names = []
        for proposal in (response or {}).get("proposals", []) or []:
            for game in proposal.get("games", []) or []:
                name = game.get("name") if isinstance(game, dict) else None
                if name and name not in names:
                    names.append(name)
        return ", ".join(names)

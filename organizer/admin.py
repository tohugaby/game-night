from django.contrib import admin

from .models import ExtractionMeasure, PartyRequest


@admin.register(PartyRequest)
class PartyRequestAdmin(admin.ModelAdmin):
    list_display = ("party_date", "nicknames", "player_count", "status", "game_names", "created_at")
    list_filter = ("status", "input_mode", "party_date")
    search_fields = ("nicknames", "game_names", "party_id")
    readonly_fields = [f.name for f in PartyRequest._meta.fields]


@admin.register(ExtractionMeasure)
class ExtractionMeasureAdmin(admin.ModelAdmin):
    """Libellé, remarque et vérité terrain modifiables ; les chiffres viennent du fichier importé."""
    list_display = ("label", "measured_at", "profiles_fully_correct", "temperature", "runs", "ground_truth", "file_name")
    list_editable = ("label",)
    list_display_links = ("measured_at",)
    readonly_fields = ("file_name", "measured_at", "model_name", "temperature", "json_schema", "runs", "players",
                       "profiles_fully_correct", "metrics", "metrics_per_run", "imported_at")

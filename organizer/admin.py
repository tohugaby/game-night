from django.contrib import admin

from .models import PartyRequest


@admin.register(PartyRequest)
class PartyRequestAdmin(admin.ModelAdmin):
    list_display = ("party_date", "nicknames", "player_count", "status", "game_names", "created_at")
    list_filter = ("status", "input_mode", "party_date")
    search_fields = ("nicknames", "game_names", "party_id")
    readonly_fields = [f.name for f in PartyRequest._meta.fields]

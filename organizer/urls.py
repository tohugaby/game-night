from django.urls import path

from . import views

app_name = "organizer"

urlpatterns = [
    path("", views.index, name="index"),
    path("soiree/<int:pk>/", views.party_result, name="result"),
    path("api/plan/", views.plan, name="plan"),
    path("api/plan/<int:pk>/", views.plan_status, name="plan_status"),
    path("api/plan/<int:pk>/cancel/", views.plan_cancel, name="plan_cancel"),
    path("api/games/", views.games_search, name="games_search"),
    path("archive/", views.archive, name="archive"),
    path("archive/<int:pk>/", views.archive_detail, name="archive_detail"),
    path("archive/<int:pk>/cancel/", views.archive_cancel, name="archive_cancel"),
    path("fiabilite/", views.reliability, name="reliability"),
]

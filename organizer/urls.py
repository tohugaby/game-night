from django.urls import path

from . import views

app_name = "organizer"

urlpatterns = [
    path("", views.index, name="index"),
    path("api/plan/", views.plan, name="plan"),
    path("api/plan/<int:pk>/", views.plan_status, name="plan_status"),
    path("api/games/", views.games_search, name="games_search"),
    path("archive/", views.archive, name="archive"),
    path("archive/<int:pk>/", views.archive_detail, name="archive_detail"),
]

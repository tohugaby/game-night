from django.urls import path

from . import views

app_name = "organizer"

urlpatterns = [
    path("", views.index, name="index"),
    path("api/plan/", views.plan, name="plan"),
]

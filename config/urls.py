from django.urls import include, path

urlpatterns = [
    path("", include("organizer.urls")),
]

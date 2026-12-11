from django.conf import settings


def theme(request):
    return {"theme": settings.SITE_THEME, "static_version": settings.STATIC_VERSION}

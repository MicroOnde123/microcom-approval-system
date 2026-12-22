from django.conf import settings


def drc_match_banner(request):
    return {
        "show_drc_match_banner": settings.SHOW_DRC_MATCH_BANNER,
    }


def seasonal_appearance(request):
    from django.db import DatabaseError
    from django.utils import timezone
    from .models import SeasonalAppearance
    if hasattr(request, "_seasonal_appearance"):
        return request._seasonal_appearance
    try:
        config = SeasonalAppearance.objects.filter(pk=1).values("enabled", "theme", "animation_policy").first()
    except DatabaseError:
        request._seasonal_appearance = {}
        return request._seasonal_appearance
    if not config or not config["enabled"] or config["theme"] not in ("christmas", "new_year"):
        request._seasonal_appearance = {}
        return request._seasonal_appearance
    today = timezone.localdate()
    request._seasonal_appearance = {"seasonal_theme": config["theme"], "seasonal_year": today.year + (today.month == 12), "seasonal_animation_policy": config["animation_policy"] if config["animation_policy"] in ("enabled", "system", "disabled") else "disabled"}
    return request._seasonal_appearance

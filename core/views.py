from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.http import JsonResponse, Http404
from django.shortcuts import render
from django.views.decorators.http import require_POST
from django.utils.translation import get_language
from .context_processors import seasonal_appearance
from .appreciation import words_for, assignment

@login_required
def dashboard(request):
    season = seasonal_appearance(request)
    context = {"seasonal_first_name": (request.user.first_name or request.user.full_name or request.user.username).split()[0]}
    if season:
        try:
            gift = assignment(request.user, season["seasonal_theme"], season["seasonal_year"])
            word = words_for(season["seasonal_theme"])[gift.word_index]
            french = (get_language() or "").startswith("fr")
            context.update({"gift_word": word[1 if french else 0], "gift_message": word[3 if french else 2], "gift_opened": gift.opened, "dashboard_celebrated": gift.dashboard_celebrated})
        except (DatabaseError, IndexError):
            pass
    return render(request, "core/dashboard.html", context)

@login_required
@require_POST
def open_seasonal_gift(request):
    season = seasonal_appearance(request)
    if not season:
        raise Http404
    try:
        gift = assignment(request.user, season["seasonal_theme"], season["seasonal_year"])
        if not gift.opened:
            gift.opened = True
            gift.save(update_fields=["opened"])
    except DatabaseError:
        return JsonResponse({"ok": False}, status=503)
    return JsonResponse({"ok": True})


@login_required
@require_POST
def claim_new_year_celebration(request):
    from .models import SeasonalAppreciation
    season = seasonal_appearance(request)
    if not season or season["seasonal_theme"] != "new_year":
        raise Http404
    try:
        gift = assignment(request.user, "new_year", season["seasonal_year"])
        claimed = SeasonalAppreciation.objects.filter(pk=gift.pk, dashboard_celebrated=False).update(dashboard_celebrated=True)
    except DatabaseError:
        return JsonResponse({"celebrate": False}, status=503)
    return JsonResponse({"celebrate": bool(claimed)})

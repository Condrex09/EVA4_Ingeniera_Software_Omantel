from omantel_capacitacion.i18n import get_lang, get_translations


def app_context(request):
    lang = get_lang(request)
    t = get_translations(lang)
    employee = getattr(request, 'employee', None)
    if employee is None and getattr(request, 'user', None) and request.user.is_authenticated:
        employee = getattr(request.user, 'employee', None)

    unread_alerts_count = 0
    recent_alerts = []
    try:
        from reports.models import ReinforcementAlert
        qs = ReinforcementAlert.objects.filter(is_resolved=False).order_by('-created_at')
        unread_alerts_count = qs.count()
        recent_alerts = list(qs[:5])
    except Exception:
        pass

    return {
        'lang': lang,
        't': t,
        'is_rtl': lang == 'ar',
        'current_employee': employee,
        'unread_alerts_count': unread_alerts_count,
        'recent_alerts': recent_alerts,
    }

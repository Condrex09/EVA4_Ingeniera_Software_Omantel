from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from accounts.permissions import require_roles
from enrollments.models import AuditLog
from erp_sim.models import ERPConfiguration, ERPRoleMapping, ERPSyncLog
from erp_sim.services import ERPOracleSimulatorService


@require_http_methods(['GET', 'POST'])
@require_roles('admin')
def erp_config_view(request):
    config = ERPConfiguration.get_solo()

    if request.method == 'POST':
        action = request.POST.get('action', 'save_config')
        if action == 'sync_now':
            sync_log = ERPOracleSimulatorService.sync_employees(
                actor_user=request.user, include_new_batch=True
            )
            messages.success(request, sync_log.detail)
            return redirect('/erp-config/')

        go_live = request.POST.get('go_live_date')
        on_target = int(request.POST.get('threshold_on_target') or 80)
        attention = int(request.POST.get('threshold_attention') or 70)
        inactivity = int(request.POST.get('inactivity_alert_days') or 60)

        if go_live:
            config.go_live_date = go_live
        config.threshold_on_target = max(1, min(100, on_target))
        config.threshold_attention = max(1, min(config.threshold_on_target, attention))
        config.inactivity_alert_days = max(1, inactivity)
        config.save()

        AuditLog.log(
            request.user,
            'UPDATE_ERP_CONFIG',
            'ERPConfiguration',
            f'Umbrales actualizados: En objetivo >= {config.threshold_on_target}%, Atención >= {config.threshold_attention}%, Inactividad {config.inactivity_alert_days} días.',
            'SUCCESS',
        )
        messages.success(request, 'Configuración ERP guardada correctamente.')
        return redirect('/erp-config/')

    sync_logs = ERPSyncLog.objects.all()[:15]
    role_mappings = ERPRoleMapping.objects.select_related('module').all()

    return render(request, 'erp_sim/erp_config.html', {
        'active_nav': 'erp_config',
        'config': config,
        'sync_logs': sync_logs,
        'role_mappings': role_mappings,
    })

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView

from apps.survey.views import (
    create_response,
    is_survey_host,
    list_responses,
    survey_admin_page,
    update_response_status,
)
from apps.dashboard.views import (
    super_admin_overview,
    admin_marchands,
    admin_marchand_detail,
    admin_abonnements,
    admin_devises,
    admin_integrations,
    admin_logs,
    admin_parametres
)


def admin_root(request):
    if is_survey_host(request):
        return survey_admin_page(request)
    return super_admin_overview(request)


urlpatterns = [
    # Register the django admin namespace (required internally by django.contrib.admin)
    # This URL is intentionally obscured and not linked anywhere in the UI.
    path('_sys/django-admin/', admin.site.urls),

    # Custom Admin Dashboard routes (replacing the django admin site interface entirely)
    path('admin/', admin_root, name='admin_overview'),
    path('admin/marchands/', admin_marchands, name='admin_marchands'),
    path('admin/marchands/<int:merchant_id>/', admin_marchand_detail, name='admin_marchand_detail'),
    path('admin/abonnements/', admin_abonnements, name='admin_abonnements'),
    path('admin/devises/', admin_devises, name='admin_devises'),
    path('admin/integrations/', admin_integrations, name='admin_integrations'),
    path('admin/logs/', admin_logs, name='admin_logs'),
    path('admin/parametres/', admin_parametres, name='admin_parametres'),

    path('manifest.json', TemplateView.as_view(template_name='pwa/manifest.json', content_type='application/json'), name='manifest_json'),
    path('sw.js', TemplateView.as_view(template_name='pwa/sw.js', content_type='application/javascript'), name='sw_js'),
    path('offline/', TemplateView.as_view(template_name='pwa/offline.html'), name='offline'),
    path('', include('apps.loyalty.urls')),
    path('compte/', include('apps.accounts.urls')),
    path('tableau-de-bord/', include('apps.dashboard.urls')),
    path('portefeuille/', include('apps.wallet.urls')),
    path('api/', include('apps.api.urls')),
    path('enquete/api/reponses/nouvelle/', create_response, name='survey_response_create'),
    path('enquete/api/reponses/', list_responses, name='survey_responses'),
    path('enquete/api/reponses/<str:code>/', update_response_status, name='survey_response_status'),
    path('facturation/', include('apps.billing.urls')),
    path('mentions-legales/', include('apps.loyalty.legal_urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)




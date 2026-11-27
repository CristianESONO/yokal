from django.urls import path
from . import views
from . import views_export
from . import views_onboarding
from . import views_locations

app_name = 'dashboard'

urlpatterns = [
    path('', views.overview, name='overview'),
    path('clients/', views.customers, name='customers'),
    path('clients/<uuid:token>/approuver/', views.approve_membership_view, name='approve_membership'),
    path('clients/<uuid:token>/rejeter/', views.reject_membership_view, name='reject_membership'),
    path('clients/<uuid:token>/revoquer/', views.revoke_membership_view, name='revoke_membership'),
    path('scanner/', views.scanner, name='scanner'),
    path('statistiques/', views.stats, name='stats'),
    path('transactions/', views.transactions, name='transactions'),
    path('notifications/', views.notifications, name='notifications'),
    # Paramètres & Compte
    path('programmes/', views.programs, name='programs'),
    path('programmes/changer/', views.switch_program, name='switch_program'),
    path('parametres/', views.merchant_settings, name='settings'),
    path('parametres/emplacements/', views_locations.locations_list, name='locations'),
    path('parametres/emplacements/creer/', views_locations.location_create, name='location_create'),
    path('parametres/emplacements/<int:location_id>/modifier/', views_locations.location_edit, name='location_edit'),
    path('parametres/emplacements/<int:location_id>/supprimer/', views_locations.location_delete, name='location_delete'),
    path('mon-compte/', views.account, name='account'),
    path('abonnement/', views.billing, name='billing'),
    path('abonnement/paiement/<int:plan_id>/', views.billing_checkout, name='billing_checkout'),
    path('abonnement/succes/', views.billing_success, name='billing_success'),
    path('abonnement/annulation/', views.billing_cancel, name='billing_cancel'),
    path('aide/', views.help_page, name='help'),
    # Autres
    path('clients/<uuid:card_id>/detail/', views.customer_detail_ajax, name='customer_detail_ajax'),
    # Exports
    path('exporter/clients/', views_export.export_customers_csv, name='export_customers'),
    path('exporter/transactions/', views_export.export_transactions_csv, name='export_transactions'),
    path('exporter/recompenses/', views_export.export_rewards_csv, name='export_rewards'),
    # Onboarding / Démarrage
    path('demarrage/', views_onboarding.onboarding_checklist, name='onboarding'),
    path('demarrage/valider/<str:step_type>/', views_onboarding.mark_step_complete, name='onboarding_complete'),
    path('demarrage/statut/', views_onboarding.get_onboarding_status, name='onboarding_status'),
]

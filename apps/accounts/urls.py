from django.urls import path
from . import views
from . import views_whatsapp

app_name = 'accounts'

urlpatterns = [
    path('inscription/', views.register_view, name='register'),
    path('connexion/', views.login_view, name='login'),
    path('deconnexion/', views.logout_view, name='logout'),
    path('session/', views.session_status, name='session_status'),
    path('rejoindre-equipe/<str:token>/', views.join_team, name='join_team'),
    path('inviter-equipe/', views.invite_team, name='invite_team'),
    path('annuler-invitation/<int:member_id>/', views.cancel_invitation, name='cancel_invitation'),
    path('retirer-membre/<int:member_id>/', views.remove_team_member, name='remove_team_member'),
    # WhatsApp
    path('whatsapp/connecter/', views_whatsapp.connect_whatsapp, name='whatsapp_connect'),
    path('whatsapp/code-couplage/', views_whatsapp.whatsapp_pairing_code, name='whatsapp_pairing_code'),
    path('whatsapp/qrcode/', views_whatsapp.whatsapp_qrcode, name='whatsapp_qrcode'),
    path('whatsapp/statut/', views_whatsapp.whatsapp_status, name='whatsapp_status'),
    path('whatsapp/deconnecter/', views_whatsapp.disconnect_whatsapp, name='whatsapp_disconnect'),
    path('whatsapp/activer/', views_whatsapp.toggle_whatsapp_notifications, name='whatsapp_toggle'),
    path('whatsapp/notifier-groupe/', views_whatsapp.bulk_whatsapp_notification, name='whatsapp_bulk_notify'),
    path('whatsapp/parametres/mettre-a-jour/', views_whatsapp.update_whatsapp_settings, name='update_whatsapp_settings'),
]

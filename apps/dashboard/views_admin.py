from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required as django_staff_member_required
from django.contrib import messages
from django.db.models import Count, Sum
from django.conf import settings as django_settings
from django.utils import timezone
from django.contrib.auth.models import User

from apps.accounts.models import MerchantProfile
from apps.loyalty.models import LoyaltyProgram, LoyaltyCard, StampHistory, Currency
from apps.billing.models import SubscriptionPlan, MerchantSubscription, SubscriptionPayment
from apps.billing.services import ensure_merchant_subscription, send_renewal_notification, seed_default_plans


def staff_member_required(view_func):
    return django_staff_member_required(view_func, login_url='accounts:login')


@staff_member_required
def super_admin_overview(request):
    """Global dashboard for Yokalma platform owner."""
    total_merchants = MerchantProfile.objects.all().count()
    total_cards = LoyaltyCard.objects.all().count()
    total_transactions = StampHistory.objects.all().count()
    
    # Calculate volume of transactions (sum of all stamp history amounts)
    total_volume = StampHistory.objects.aggregate(total=Sum('amount'))['total'] or 0
    
    # Calculate cards created today for trend
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    cards_today = LoyaltyCard.objects.filter(created_at__gte=today_start).count()
    
    # KPI: MRR (Monthly Recurring Revenue)
    current_month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    active_subscriptions = MerchantSubscription.objects.filter(
        status='active',
        current_period_end__gte=timezone.now()
    ).select_related('plan')
    mrr = sum(sub.plan.price for sub in active_subscriptions)
    
    # KPI: Churn Rate (last 30 days)
    thirty_days_ago = timezone.now() - timezone.timedelta(days=30)
    canceled_subscriptions = MerchantSubscription.objects.filter(
        status='canceled',
        updated_at__gte=thirty_days_ago
    ).count()
    total_active_thirty_days_ago = MerchantSubscription.objects.filter(
        updated_at__gte=thirty_days_ago
    ).count()
    churn_rate = (canceled_subscriptions / total_active_thirty_days_ago * 100) if total_active_thirty_days_ago > 0 else 0
    
    # KPI: Active Cards (cards with activity in last 30 days)
    active_cards = LoyaltyCard.objects.filter(
        history__stamped_at__gte=thirty_days_ago
    ).distinct().count()
    
    # KPI: Stamps per day (average last 7 days)
    seven_days_ago = timezone.now() - timezone.timedelta(days=7)
    stamps_last_7_days = StampHistory.objects.filter(
        stamped_at__gte=seven_days_ago
    ).count()
    stamps_per_day = stamps_last_7_days / 7
    
    recent_merchants = MerchantProfile.objects.all().order_by('-created_at')[:5]
    recent_activity = StampHistory.objects.all().select_related(
        'card', 'card__program', 'card__program__merchant'
    ).order_by('-stamped_at')[:10]
    
    active_currencies = Currency.objects.filter(is_active=True)
    
    context = {
        'admin_active': 'overview',
        'total_merchants': total_merchants,
        'total_cards': total_cards,
        'total_transactions': total_transactions,
        'total_volume': total_volume,
        'cards_today': cards_today,
        'recent_merchants': recent_merchants,
        'recent_activity': recent_activity,
        'active_currencies': active_currencies,
        'mrr': mrr,
        'churn_rate': round(churn_rate, 1),
        'active_cards': active_cards,
        'stamps_per_day': round(stamps_per_day, 1),
        'active_subscriptions_count': active_subscriptions.count(),
    }
    return render(request, 'dashboard/admin/overview.html', context)


@staff_member_required
def admin_marchands(request):
    search_query = request.GET.get('q', '').strip()
    # Optimized: annotate card_count in a single SQL query instead of N+1 loop
    merchants_qs = MerchantProfile.objects.annotate(
        card_count=Count('programs__cards')
    ).select_related('user').order_by('-created_at')

    if search_query:
        merchants_qs = merchants_qs.filter(business_name__icontains=search_query)

    first_of_month = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    context = {
        'admin_active': 'marchands',
        'merchants': merchants_qs,
        'search_query': search_query,
        'total_merchants': MerchantProfile.objects.count(),
        'active_count': MerchantProfile.objects.filter(api_key_active=True).count(),
        'total_cards': LoyaltyCard.objects.count(),
        'new_this_month': MerchantProfile.objects.filter(created_at__gte=first_of_month).count(),
    }
    return render(request, 'dashboard/admin/marchands.html', context)


@staff_member_required
def admin_marchand_detail(request, merchant_id):
    merchant = get_object_or_404(MerchantProfile, id=merchant_id)
    programs = merchant.programs.all().select_related('currency')
    recent_cards = LoyaltyCard.objects.filter(program__merchant=merchant).order_by('-created_at')[:10]
    total_cards = LoyaltyCard.objects.filter(program__merchant=merchant).count()
    total_transactions = StampHistory.objects.filter(card__program__merchant=merchant).count()

    context = {
        'admin_active': 'marchands',
        'merchant': merchant,
        'programs': programs,
        'recent_cards': recent_cards,
        'total_cards': total_cards,
        'total_transactions': total_transactions,
    }
    return render(request, 'dashboard/admin/marchand_detail.html', context)


@staff_member_required
def admin_devises(request):
    if request.method == 'POST':
        toggle_id = request.POST.get('toggle_id')
        if toggle_id:
            c = Currency.objects.filter(id=toggle_id).first()
            if c:
                c.is_active = not c.is_active
                c.save(update_fields=['is_active'])
                messages.success(request, f"Devise {c.code} {'activée' if c.is_active else 'désactivée'}.")
        else:
            code = request.POST.get('code', '').strip().upper()
            name = request.POST.get('name', '').strip()
            symbol = request.POST.get('symbol', '').strip()
            if code and name and symbol:
                _, created = Currency.objects.get_or_create(code=code, defaults={'name': name, 'symbol': symbol, 'is_active': True})
                if created:
                    messages.success(request, f"Devise {code} ajoutée.")
                else:
                    messages.error(request, f"La devise {code} existe déjà.")
        return redirect('admin_devises')

    currencies = Currency.objects.all().order_by('code')
    return render(request, 'dashboard/admin/devises.html', {
        'admin_active': 'devises',
        'currencies': currencies,
    })


@staff_member_required
def admin_logs(request):
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    first_of_month = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    logs = StampHistory.objects.all().select_related(
        'card', 'card__program', 'card__program__merchant'
    ).order_by('-stamped_at')[:100]
    total_volume = StampHistory.objects.aggregate(total=Sum('amount'))['total'] or 0

    context = {
        'admin_active': 'logs',
        'logs': logs,
        'total_logs': StampHistory.objects.count(),
        'today_logs': StampHistory.objects.filter(stamped_at__gte=today_start).count(),
        'month_logs': StampHistory.objects.filter(stamped_at__gte=first_of_month).count(),
        'total_volume': total_volume,
    }
    return render(request, 'dashboard/admin/logs.html', context)


@staff_member_required
def admin_integrations(request):
    context = {
        'admin_active': 'integrations',
        'wallet_issuer_id': getattr(django_settings, 'GOOGLE_WALLET_ISSUER_ID', ''),
        'wallet_linked_count': LoyaltyCard.objects.filter(google_wallet_linked=True).count(),
        'evolution_url': getattr(django_settings, 'EVOLUTION_API_URL', ''),
        'whatsapp_connected_count': MerchantProfile.objects.filter(whatsapp_connected=True).count(),
        'whatsapp_enabled_count': MerchantProfile.objects.filter(whatsapp_enabled=True).count(),
    }
    return render(request, 'dashboard/admin/integrations.html', context)


@staff_member_required
def admin_abonnements(request):
    if not SubscriptionPlan.objects.exists():
        seed_default_plans()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'create_plan':
            max_cards = request.POST.get('max_cards', '').strip()
            max_programs = request.POST.get('max_programs', '').strip()
            SubscriptionPlan.objects.create(
                name=request.POST.get('name', '').strip(),
                slug=request.POST.get('slug', '').strip(),
                price=int(request.POST.get('price', 0) or 0),
                max_cards=int(max_cards) if max_cards else None,
                max_programs=int(max_programs) if max_programs else None,
                includes_api=bool(request.POST.get('includes_api')),
                includes_whatsapp_unlimited=bool(request.POST.get('includes_whatsapp_unlimited')),
                includes_google_wallet=bool(request.POST.get('includes_google_wallet')),
                is_popular=bool(request.POST.get('is_popular')),
                is_active=True,
                features=[f.strip() for f in request.POST.get('features', '').split('\n') if f.strip()],
            )
            messages.success(request, 'Plan créé avec succès.')
            return redirect('admin_abonnements')

        if action == 'delete_plan':
            plan = get_object_or_404(SubscriptionPlan, id=request.POST.get('plan_id'))
            if plan.is_trial:
                messages.error(request, 'Le plan Essai ne peut pas être supprimé.')
            else:
                plan.is_active = False
                plan.save(update_fields=['is_active'])
                messages.success(request, f'Plan « {plan.name} » désactivé.')
            return redirect('admin_abonnements')

        if action == 'notify_renewal':
            sub = get_object_or_404(MerchantSubscription, id=request.POST.get('subscription_id'))
            if send_renewal_notification(sub):
                messages.success(request, f'Notification envoyée à {sub.merchant.business_name}.')
            else:
                messages.warning(request, 'Impossible d\'envoyer la notification (email manquant).')
            return redirect('admin_abonnements')

    plans = SubscriptionPlan.objects.filter(is_active=True).order_by('sort_order')
    # Optimized: annotate card_count to eliminate N+1 queries
    merchants = MerchantProfile.objects.annotate(
        card_count=Count('programs__cards')
    ).select_related('subscription__plan', 'user').order_by('-created_at')

    for m in merchants:
        if not hasattr(m, 'subscription') or m.subscription is None:
            ensure_merchant_subscription(m)
            m.refresh_from_db()

    subscriptions = MerchantSubscription.objects.select_related('merchant', 'plan').order_by('-updated_at')

    context = {
        'admin_active': 'abonnements',
        'plans': plans,
        'merchants': merchants,
        'subscriptions': subscriptions,
        'compliant_count': sum(1 for s in subscriptions if s.is_compliant),
        'past_due_count': sum(1 for s in subscriptions if not s.is_compliant),
    }
    return render(request, 'dashboard/admin/abonnements.html', context)


@staff_member_required
def admin_parametres(request):
    context = {
        'admin_active': 'parametres',
        'total_merchants': MerchantProfile.objects.count(),
        'total_cards': LoyaltyCard.objects.count(),
        'total_transactions': StampHistory.objects.count(),
        'total_currencies': Currency.objects.filter(is_active=True).count(),
        'wallet_count': LoyaltyCard.objects.filter(google_wallet_linked=True).count(),
        'staff_users': User.objects.filter(is_staff=True).order_by('-last_login'),
    }
    return render(request, 'dashboard/admin/parametres.html', context)
